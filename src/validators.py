import json
import jsonschema
import re  # 新增：用于提取纯JSON（处理LLM输出格式不纯问题）
from src.schemas import REQUIREMENTS_SCHEMA, BDD_SCHEMA, SEQUENCE_SCHEMA

SCHEMA_MAP = {"Requirements": REQUIREMENTS_SCHEMA, "BDD": BDD_SCHEMA, "Sequence": SEQUENCE_SCHEMA}


def parse_json_maybe(obj):
    """
    修复核心：强制所有分支返回2个值（解析结果, 错误信息），避免解包失败
    处理逻辑：
    1. 输入为None → 返回(None, 错误信息)
    2. 输入为字符串 → 清洗后解析，返回(解析结果/None, 错误信息/None)
    3. 输入为非字符串 → 只支持dict/list（JSON合法类型），否则返回错误
    """
    # 1. 处理极端情况：输入为None
    if obj is None:
        return None, "input cannot be None (invalid for JSON parsing)"

    # 2. 输入为字符串：清洗后尝试解析
    if isinstance(obj, str):
        try:
            # 清洗LLM常见的格式问题：去除前后空格、多余换行、注释
            cleaned_obj = obj.strip().replace("\n", "").replace("\r", "")
            # 额外处理：若LLM返回"```json {...} ```"格式，提取中间的JSON
            if cleaned_obj.startswith("```") and cleaned_obj.endswith("```"):
                cleaned_obj = re.search(r"```json([\s\S]*?)```", cleaned_obj)
                if cleaned_obj:
                    cleaned_obj = cleaned_obj.group(1).strip()  # 只保留JSON部分
            # 解析清洗后的字符串
            parsed_data = json.loads(cleaned_obj)
            return parsed_data, None  # 解析成功：(结果, 无错误)
        except json.JSONDecodeError as e:
            # 精准捕获JSON解析错误，返回具体位置（便于调试）
            return None, f"JSON decode failed at position {e.pos}: {e.msg} (cleaned input: {cleaned_obj[:60]}...)"
        except Exception as e:
            # 其他意外错误（如字符串格式异常）
            return None, f"unexpected error parsing string: {str(e)}"

    # 3. 输入为非字符串：只支持JSON合法的顶层类型（dict/list）
    else:
        if isinstance(obj, (dict, list)):
            return obj, None  # 合法类型：(结果, 无错误)
        else:
            # 不支持的类型（如int/bool/None）
            return None, f"unsupported input type: {type(obj).__name__} (only string/dict/list allowed for JSON)"


def validate_json_string(json_obj):
    """
    修复：增加返回值长度校验，避免parse_json_maybe异常时解包失败
    同时优化序列图语义检查（过滤空序列号、处理参与者为空）
    """
    # 新增：先校验parse_json_maybe的返回值（确保是2个值，避免解包崩溃）
    parse_result = parse_json_maybe(json_obj)
    if len(parse_result) != 2:
        return False, f"internal error: parse_json_maybe returned {len(parse_result)} values (expected 2)", None
    
    # 正常解包（此时必然是2个值）
    parsed, err = parse_result

    # 1. 先判断解析是否有错误
    if err:
        return False, err, None

    # 2. 判断解析结果是否为空（避免后续调用parsed.get()报错）
    if parsed is None:
        return False, "parsed JSON result is empty", None

    # 3. 匹配对应的Schema（根据diagram_type）
    diag = parsed.get("diagram_type")
    schema = SCHEMA_MAP.get(diag)
    if not schema:
        valid_diags = list(SCHEMA_MAP.keys())
        return False, f"unknown diagram_type: '{diag}' (valid types: {valid_diags})", parsed

    # 4. Schema格式验证
    try:
        jsonschema.validate(instance=parsed, schema=schema)
    except jsonschema.ValidationError as e:
        # 精准返回Schema错误位置（如"requirements[0].id is required"）
        return False, f"schema validation failed: {e.message} (path: {'/'.join(map(str, e.path))})", parsed
    except Exception as e:
        return False, f"unexpected schema error: {str(e)}", parsed

    # 5. 语义检查（按图表类型补充兜底）
    if diag == "Sequence":
        msgs = parsed.get("messages", [])
        participants = parsed.get("participants", [])
        
        # 5.1 检查序列号：过滤空值，确保从1开始连续
        valid_nums = [m.get("sequence_number") for m in msgs if m.get("sequence_number") is not None]
        if not valid_nums:  # 无有效序列号
            return False, "sequence diagram has no valid 'sequence_number' in messages", parsed
        if sorted(valid_nums) != list(range(1, len(valid_nums) + 1)):
            return False, f"sequence_number must be contiguous starting at 1 (got: {sorted(valid_nums)})", parsed
        
        # 5.2 检查参与者：确保消息的source/target在参与者列表中
        part_names = {p["name"] for p in participants if "name" in p}  # 过滤无name的无效参与者
        if not part_names:  # 无有效参与者
            return False, "sequence diagram has no valid participants (missing 'name' field)", parsed
        for idx, msg in enumerate(msgs, 1):
            src = msg.get("source")
            tgt = msg.get("target")
            if src not in part_names or tgt not in part_names:
                return False, f"message {idx} (seq_num: {msg.get('sequence_number')}) has invalid participant: source='{src}', target='{tgt}' (valid participants: {part_names})", parsed

    return True, "ok", parsed


def request_fix(client, model, system_prompt, user_original, bad_json_str, error_msg):
    """使用统一的 LLMClient.chat 调用修复 JSON"""
    fix_user = (
        f"CRITICAL: Your previous output failed JSON validation. Error details:\n{error_msg}\n"
        "MANDATORY RULES FOR FIX:\n"
        "1. Return ONLY the corrected JSON object (no explanation, no comments, no extra text).\n"
        "2. Strictly follow the original schema (e.g., sequence_number must start at 1, participants must exist).\n"
        "3. Do NOT add new fields or remove required fields (e.g., 'diagram_type', 'requirements.id').\n\n"
        "Previous invalid JSON:\n" + str(bad_json_str) + "\n\n"
        "Original user requirement (context for fix):\n" + str(user_original)
    )

    # 统一调用 LLMClient 接口
    fixed_output = client.chat(system_prompt, fix_user)
    return fixed_output


def validate_and_fix(client, model, system_prompt, user_original, llm_output, max_rounds=2):
    """尝试验证并修复 LLM 输出"""
    ok, msg, parsed = validate_json_string(llm_output)
    if ok:
        return True, parsed

    # 最多尝试 N 轮修复
    for i in range(max_rounds):
        print(f"Validation failed (round {i+1}/{max_rounds}): {msg[:80]}...")
        fixed = request_fix(client, model, system_prompt, user_original, llm_output, msg)
        ok, msg, parsed = validate_json_string(fixed)
        if ok:
            print(f"Successfully fixed JSON after {i+1} round(s).")
            return True, parsed
        llm_output = fixed  # 下一轮继续用修复后的结果
    # 修复失败
    return False, {"error": msg, "last_fixed_output": llm_output}
