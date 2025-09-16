# 文件: tests/test_ea_connector.py
import json
import sys
import os

# 自动加 src 目录到 sys.path
current_file_path = os.path.abspath(__file__)
tests_dir = os.path.dirname(current_file_path)
project_root = os.path.dirname(tests_dir)
sys.path.insert(0, project_root)

from src.ea_connector import execute_ea_automation

# === 请先在 EA 里新建一个包，右键复制 GUID 粘贴到这里 ===
PACKAGE_GUID = "{FA6B7ADD-E85A-4e4a-9461-04E0C4DC6F3F}"


def test_requirements():
    model_json = {
  "diagram_type": "Requirements",
  "requirements": [
    {
      "id": "REQ-01",
      "text": "R1"
    },
    {
      "id": "REQ-02",
      "text": "R2"
    }
  ],
  "relationships": [
    {
      "source": "REQ-01",
      "target": "REQ-02",
      "type": "refine",
      "confidence": 0.7
    },
    {
      "source": "REQ-02",
      "target": "REQ-01",
      "type": "trace",
      "confidence": 0.7
    }
  ]
}
    print("\n=== 测试 Requirements 图 ===")
    execute_ea_automation(json.dumps(model_json), PACKAGE_GUID)


def test_bdd():
    model_json = {
  "diagram_type": "BDD",
  "elements": [
    {
      "id": "B1",
      "name": "A",
      "stereotype": "block"
    },
    {
      "id": "B2",
      "name": "B",
      "stereotype": "block"
    }
  ],
  "connectors": [
    {
      "source": "B1",
      "target": "B2",
      "type": "composition"
    }
  ]
}
    print("\n=== 测试 BDD 图 ===")
    execute_ea_automation(json.dumps(model_json), PACKAGE_GUID)


def test_sequence():
    model_json = {
  "diagram_type": "Sequence",
  "participants": [
    {
      "name": "A",
      "type": "component"
    },
    {
      "name": "B",
      "type": "component"
    }
  ],
  "messages": [
    {
      "sequence_number": 5,
      "source": "A",
      "target": "B",
      "name": "m5",
      "message_type": "sync"
    },
    {
      "sequence_number": 3,
      "source": "A",
      "target": "B",
      "name": "mX",
      "message_type": "sync"
    }
  ]
}
    print("\n=== 测试 Sequence 图 ===")
    execute_ea_automation(json.dumps(model_json), PACKAGE_GUID)


if __name__ == "__main__":
    test_requirements()
    test_bdd()
    test_sequence()
    print("\n✔ 所有测试已执行，请到 EA 界面检查图表结果。")
