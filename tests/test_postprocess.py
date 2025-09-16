# tests/run_postprocess_tests.py
import sys
import os
import json
import traceback

# 自动添加项目根目录到 sys.path
current_file_path = os.path.abspath(__file__)
tests_dir = os.path.dirname(current_file_path)
project_root = os.path.dirname(tests_dir)
sys.path.insert(0, project_root)

from src.postprocess import postprocess

# 保存输出 JSON 到文件
def save_output_json(name: str, data: dict):
    out_dir = os.path.join(project_root, "outputs", "fixed")
    os.makedirs(out_dir, exist_ok=True)
    filename = os.path.join(out_dir, f"{name}.json")
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"💾 已保存输出到 {filename}")

def run_test(name, inp, check_func):
    print(f"\n=== 运行测试: {name} ===")
    try:
        out = postprocess(inp)  # 使用总入口
        print(">>> 输出 JSON:")
        print(json.dumps(out, indent=2, ensure_ascii=False))

        # 保存 JSON
        save_output_json(name.replace(" ", "_"), out)

        # 执行检查函数
        check_func(out)
        print("✅ 通过")
    except AssertionError as e:
        print(f"❌ 断言失败: {e}")
        traceback.print_exc()
    except Exception as e:
        print(f"❌ 执行出错: {e}")
        traceback.print_exc()

# ----- 检查函数 ----- #
def check_requirements(out):
    ids = [r["id"] for r in out["requirements"]]
    assert ids.count("REQ-01") == 1, f"REQ-01 未去重: {ids}"
    types = [r["type"] for r in out.get("relationships", [])]
    assert "refine" in types or "deriveReqt" in types, f"没有找到 refine/deriveReqt: {types}"
    assert any(r.get("review_needed") for r in out.get("relationships", [])), "缺少 review_needed 标记"
    missing_type = [r for r in out.get("relationships", []) if r.get("source") == "REQ-02"]
    assert missing_type, "没有找到 source=REQ-02 的关系"
    rel = missing_type[0]
    assert rel.get("type") == "trace", f"缺失 type 没被设为 trace: {rel}"
    assert "confidence" in rel and isinstance(rel["confidence"], float), f"confidence 未填或类型错误: {rel}"

def check_bdd(out):
    ids = [e["id"] for e in out.get("elements", [])]
    assert ids.count("B1") == 1, f"B1 未去重: {ids}"
    conn_types = {c.get("type") for c in out.get("connectors", [])}
    ok_types = {"composition", "aggregation", "association", "generalization", "dependency"}
    assert conn_types & ok_types, f"connector 类型未规范化: {conn_types}"
    missing_targets = [c for c in out.get("connectors", []) if c.get("target") == "B3"]
    assert missing_targets, "期望存在 target=B3 的 connector"
    assert any(c.get("review_needed") for c in missing_targets), f"target=B3 未标 review_needed: {missing_targets}"

def check_sequence(out):
    msgs = out.get("messages", [])
    assert msgs, "messages 为空"
    seqs = [m["sequence_number"] for m in msgs]
    assert seqs == list(range(1, len(seqs) + 1)), f"sequence_number 未重写为连续 1..n: {seqs}"
    bad_msgs = [m for m in msgs if m.get("source") == "Unknown"]
    assert bad_msgs, "找不到 source=Unknown 的消息"
    assert bad_msgs[0].get("review_needed", False) is True, f"Unknown 未标 review_needed: {bad_msgs[0]}"

print(">>> main 开始执行") 

def main():
    # 1) Requirements 测试
    req_input = {
        "diagram_type": "Requirements",
        "requirements": [
            {"id": "REQ-01", "text": "R1"},
            {"id": "REQ-01", "text": "R1 duplicate"},
            {"id": "REQ-02", "text": "R2"},
        ],
        "relationships": [
            {"source": "REQ-01", "target": "REQ-02", "type": "细化"},
            {"source": "REQ-XX", "target": "REQ-01", "type": "derive"},
            {"source": "REQ-02", "target": "REQ-01"},  # type 缺失
        ],
    }
    run_test("Requirements_去重与关系规范化", req_input, check_requirements)

    # 2) BDD 测试
    bdd_input = {
        "diagram_type": "BDD",
        "elements": [
            {"id": "B1", "name": "A", "stereotype": "block"},
            {"id": "B1", "name": "A dup", "stereotype": "block"},
            {"id": "B2", "name": "B", "stereotype": "block"},
        ],
        "connectors": [
            {"source": "B1", "target": "B2", "type": "组成"},
            {"source": "B1", "target": "B3", "type": "依赖"},
        ],
    }
    run_test("BDD_去重与连接器规范化", bdd_input, check_bdd)

    # 3) Sequence 测试
    seq_input = {
        "diagram_type": "Sequence",
        "participants": [
            {"name": "A", "type": "component"},
            {"name": "B", "type": "component"},
        ],
        "messages": [
            {"sequence_number": 5, "source": "A", "target": "B", "name": "m5", "message_type": "sync"},
            {"sequence_number": 2, "source": "Unknown", "target": "B", "name": "m2", "message_type": "async"},
            {"sequence_number": 3, "source": "A", "target": "B", "name": "mX", "message_type": "sync"},
        ],
    }
    run_test("Sequence_重编号与参与者检查", seq_input, check_sequence)

if __name__ == "__main__":
    main()
