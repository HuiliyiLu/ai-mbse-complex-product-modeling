# 文件名: src/postprocess.py
import json
from jsonschema import validate, ValidationError
from src.schemas import REQUIREMENTS_SCHEMA, BDD_SCHEMA, SEQUENCE_SCHEMA

# ========== 基础验证 ==========
def validate_json(obj, schema):
    """用 schema 验证 JSON 结构"""
    if isinstance(obj, str):
        try:
            obj = json.loads(obj)
        except Exception as e:
            return False, f"JSON decode error: {e}", None
    try:
        validate(instance=obj, schema=schema)
        return True, "ok", obj
    except ValidationError as e:
        return False, f"Schema error: {e.message}", obj

# ========== 需求图处理 ==========
def refine_req_relationships(relationships):
    """细化需求关系类型 + 默认置信度"""
    refined = []
    for rel in relationships:
        rtype = rel.get("type", "").lower()
        if "refine" in rtype or "细化" in rtype:
            rel["type"] = "refine"
        elif "derive" in rtype or "推导" in rtype:
            rel["type"] = "deriveReqt"
        elif "satisfy" in rtype or "实现" in rtype:
            rel["type"] = "satisfy"
        elif "verify" in rtype or "验证" in rtype:
            rel["type"] = "verify"
        else:
            rel["type"] = "trace"

        if "confidence" not in rel:
            rel["confidence"] = 0.7
        refined.append(rel)
    return refined


def fix_req_consistency(diagram):
    """需求图：去重、修复引用"""
    # 去重 requirements
    seen_ids = set()
    unique_reqs = []
    for req in diagram.get("requirements", []):
        if req["id"] not in seen_ids:
            unique_reqs.append(req)
            seen_ids.add(req["id"])
    diagram["requirements"] = unique_reqs

    # relationships source/target 必须存在
    valid_ids = {r["id"] for r in unique_reqs}
    fixed_rels = []
    for rel in diagram.get("relationships", []):
        if rel["source"] in valid_ids and rel["target"] in valid_ids:
            fixed_rels.append(rel)
        else:
            rel["review_needed"] = True
            fixed_rels.append(rel)
    diagram["relationships"] = fixed_rels
    return diagram


def postprocess_requirements(obj):
    if "relationships" in obj:
        obj["relationships"] = refine_req_relationships(obj["relationships"])
    obj = fix_req_consistency(obj)
    return obj

# ========== BDD 处理 ==========
def refine_bdd_connectors(connectors):
    """规范化 BDD connector 类型"""
    refined = []
    for c in connectors:
        rtype = c.get("type", "").lower()
        if "composition" in rtype or "组成" in rtype:
            c["type"] = "composition"
        elif "aggregation" in rtype or "聚合" in rtype:
            c["type"] = "aggregation"
        elif "dependency" in rtype or "依赖" in rtype:
            c["type"] = "dependency"
        else:
            c["type"] = "association"
        refined.append(c)
    return refined


def fix_bdd_consistency(diagram):
    """确保 elements 唯一，connectors source/target 存在"""
    seen_ids = set()
    unique_elems = []
    for elem in diagram.get("elements", []):
        if elem["id"] not in seen_ids:
            unique_elems.append(elem)
            seen_ids.add(elem["id"])
    diagram["elements"] = unique_elems

    valid_ids = {e["id"] for e in unique_elems}
    fixed_connectors = []
    for conn in diagram.get("connectors", []):
        if conn["source"] in valid_ids and conn["target"] in valid_ids:
            fixed_connectors.append(conn)
        else:
            conn["review_needed"] = True
            fixed_connectors.append(conn)
    diagram["connectors"] = fixed_connectors
    return diagram


def postprocess_bdd(obj):
    if "connectors" in obj:
        obj["connectors"] = refine_bdd_connectors(obj["connectors"])
    obj = fix_bdd_consistency(obj)
    return obj

# ========== 序列图处理 ==========
# ========== 序列图处理 ==========
def fix_sequence_consistency(diagram):
    """修复参与者检查，保留原 sequence_number"""
    valid_names = {p["name"] for p in diagram.get("participants", [])}

    msgs = diagram.get("messages", [])
    for m in msgs:
        # 标记 source 或 target 非参与者的消息
        if m["source"] not in valid_names or m["target"] not in valid_names:
            m["review_needed"] = True
    # 保留原始顺序和 sequence_number
    diagram["messages"] = msgs
    return diagram

def postprocess_sequence(obj):
    return fix_sequence_consistency(obj)





def postprocess_sequence(obj):
    return fix_sequence_consistency(obj)

# ========== 总入口 ==========
def postprocess(json_str):
    """根据 diagram_type 调度不同后处理"""
    try:
        obj = json.loads(json_str) if isinstance(json_str, str) else json_str
    except Exception as e:
        raise ValueError(f"JSON decode error: {e}")

    dtype = obj.get("diagram_type")
    if dtype == "Requirements":
        ok, msg, _ = validate_json(obj, REQUIREMENTS_SCHEMA)
        if not ok:
            print("Schema 验证失败:", msg)
        return postprocess_requirements(obj)

    elif dtype == "BDD":
        ok, msg, _ = validate_json(obj, BDD_SCHEMA)
        if not ok:
            print("Schema 验证失败:", msg)
        return postprocess_bdd(obj)

    elif dtype == "Sequence":
        ok, msg, _ = validate_json(obj, SEQUENCE_SCHEMA)
        if not ok:
            print("Schema 验证失败:", msg)
        return postprocess_sequence(obj)

    else:
        raise ValueError(f"Unknown diagram_type: {dtype}")


if __name__ == "__main__":
    import pprint

    # ========== 测试需求图 ==========
    test_req = {
        "diagram_type": "Requirements",
        "requirements": [
            {"id": "REQ-01", "text": "系统应在500ms内停止"},
            {"id": "REQ-02", "text": "系统应通过安全继电器实现"}
        ],
        "relationships": [
            {"source": "REQ-02", "target": "REQ-01", "type": "refine"}
        ]
    }
    clean_req = postprocess(test_req)
    with open("clean_requirements.json", "w", encoding="utf-8") as f:
        json.dump(clean_req, f, indent=2, ensure_ascii=False)
    print("需求图 JSON 已写入 clean_requirements.json")

    # ========== 测试BDD ==========
    test_bdd = {
        "diagram_type": "BDD",
        "elements": [
            {"id": "E1", "name": "系统", "stereotype": "block"},
            {"id": "E2", "name": "传感器", "stereotype": "block"}
        ],
        "connectors": [
            {"source": "E1", "target": "E2", "type": "composition"}
        ]
    }
    clean_bdd = postprocess(test_bdd)
    with open("clean_bdd.json", "w", encoding="utf-8") as f:
        json.dump(clean_bdd, f, indent=2, ensure_ascii=False)
    print("BDD JSON 已写入 clean_bdd.json")

    # ========== 测试序列图 ==========
    test_seq = {
        "diagram_type": "Sequence",
        "participants": [
            {"name": "系统", "type": "actor"},
            {"name": "传感器", "type": "actor"}
        ],
        "messages": [
            {"sequence_number": 1, "source": "系统", "target": "传感器", "name": "请求数据", "message_type": "sync"}
        ]
    }
    clean_seq = postprocess(test_seq)
    with open("clean_sequence.json", "w", encoding="utf-8") as f:
        json.dump(clean_seq, f, indent=2, ensure_ascii=False)
    print("序列图 JSON 已写入 clean_sequence.json")
