# 文件名: tests/run_generate_one_case.py
# 在文件最顶部添加
import sys
import os

# 获取当前脚本所在目录（src目录）
current_dir = os.path.dirname(os.path.abspath(__file__))
# 获取项目根目录（src的父目录）
project_root = os.path.dirname(current_dir)
# 将项目根目录添加到Python搜索路径
sys.path.append(project_root)
# 文件: tests/run_generate_one_case.py
import json
from src import rag_pipelines
from src.llm_client import LLMClient
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

# --- 全局配置 ---
DB_DIRECTORY = "./chroma_kb"
EMBEDDING_MODEL_PATH = "./models/bge_model"

# 指定 LLM 配置 (这里用 Ollama 的 llama3)
PROVIDER = "ollama"          # 可改 "openai"
MODEL_NAME = "llama3"        # openai 时用 "gpt-4o-mini"

# --- 用例库 ---
CASES = {
    "case01": "System shall stop the robot within 500 ms when a worker enters the danger zone.",
    "case02": "The Safety PLC controls the Safety Relay which cuts power to the Robot Controller.",
    "case03": "After emergency stop, the system shall require manual reset via Operator Interface Panel.",
    "case04": "System must display three states: green (safe), yellow (warning), red (danger/stop)."
}

def run_case(case_name: str):
    """运行单个用例"""
    if case_name not in CASES:
        print(f"❌ 未找到用例 {case_name}, 可选: {list(CASES.keys())}")
        return

    print(f"\n=== 正在运行用例 {case_name} ===")
    requirement = CASES[case_name]

    # --- 初始化组件 ---
    embedding_model = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_PATH, model_kwargs={"device": "cpu"})
    db = Chroma(persist_directory=DB_DIRECTORY, embedding_function=embedding_model)
    llm = LLMClient(provider=PROVIDER, model=MODEL_NAME)

    # --- 调用需求图生成 ---
    result = rag_pipelines.generate_requirements_json(requirement, db, llm)

    # --- 保存结果 ---
    os.makedirs("outputs/raw", exist_ok=True)
    output_path = f"outputs/raw/{case_name}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"✅ 输出已保存: {output_path}")


def run_all_cases():
    """批量运行所有用例"""
    for case in CASES:
        run_case(case)


if __name__ == "__main__":
    # 默认跑全部，也可以改成 run_case("case01")
    run_all_cases()
