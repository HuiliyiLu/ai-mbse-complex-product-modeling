import src.rag_pipelines as rag_pipelines
import src.ea_connector as ea_connector
from src.llm_client import LLMClient
import sys
import win32com.client

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma




# ================= 配置区域 =================
DB_DIRECTORY = "./chroma_db"
EMBEDDING_MODEL_PATH = "./models/bge_model"

# 默认使用 Ollama 本地 llama3，也可以切换 OpenAI
LLM_PROVIDER = "ollama"   # 可选: "ollama" | "openai"
LLM_MODEL = "llama3:8b"   # 例如: "llama3:8b" | "gpt-4o-mini"

# EA 目标包 GUID（需要改成你 EA 项目里的实际包 GUID）
TARGET_PACKAGE_GUID = "{FA6B7ADD-E85A-4e4a-9461-04E0C4DC6F3F}"
# ============================================


def initialize_all():
    """初始化知识库、嵌入模型和 LLM"""
    print("\n--- 正在初始化系统组件 ---")
    try:
        # 1️⃣ 嵌入模型
        embedding_model = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_PATH,
            model_kwargs={"device": "cpu"}
        )

        # 2️⃣ 向量数据库
        db = Chroma(
            persist_directory=DB_DIRECTORY,
            embedding_function=embedding_model
        )

        # 3️⃣ LLM 客户端
        llm_client = LLMClient(provider=LLM_PROVIDER, model=LLM_MODEL)

        # 4️⃣ 测试 EA 连接
        win32com.client.Dispatch("EA.App")

        print("✅ 系统组件初始化完成")
        return db, llm_client

    except Exception as e:
        print("❌ 初始化失败，请检查以下问题：")
        print("  1. EA 是否正在运行并打开项目。")
        print("  2. Ollama 或 OpenAI 服务是否已启动。")
        print("  3. 数据库路径是否正确。")
        print(f"错误详情: {e}")
        return None, None


def run_pipeline(db, llm_client, prompt, diagram_type):
    """统一的图生成执行流程"""
    if diagram_type == "BDD":
        json_str = rag_pipelines.generate_bdd_json(prompt, db, llm_client)
    elif diagram_type == "Requirements":
        json_str = rag_pipelines.generate_requirements_json(prompt, db, llm_client)
    elif diagram_type == "Sequence":
        json_str = rag_pipelines.generate_sequence_json(prompt, db, llm_client)
    else:
        print(f"❌ 未知图类型: {diagram_type}")
        return

    if json_str:
        ea_connector.execute_ea_automation(json_str, TARGET_PACKAGE_GUID)
        print(f"✅ {diagram_type} 已生成并导入 EA")
    else:
        print(f"⚠️ {diagram_type} 生成失败")


def main():
    db, llm_client = initialize_all()
    if not all((db, llm_client)):
        sys.exit(1)

    # --- 任务1: BDD ---
    run_pipeline(
        db, llm_client,
        "Based on the safety principles, describe the core components of the collaborative robot safety system, "
        "such as the Safety PLC, Laser Scanner, and Robot Controller.",
        "BDD"
    )

    # --- 任务2: Requirements ---
    run_pipeline(
        db, llm_client,
        "List the key safety requirements for the system, including monitoring the danger zone and triggering an "
        "emergency stop. Show any trace relationships between them.",
        "Requirements"
    )

    # --- 任务3: Sequence ---
    run_pipeline(
        db, llm_client,
        "Illustrate the interaction sequence when a human worker enters the Red Zone, causing the Laser Scanner to "
        "detect them and instruct the Safety PLC to stop the Robot Controller.",
        "Sequence"
    )

    print("\n🎉 所有任务执行完毕！请到 EA 界面查看生成的 SysML 图。")


if __name__ == "__main__":
    if "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" in TARGET_PACKAGE_GUID.lower():
        print("❌ 请先修改 TARGET_PACKAGE_GUID 为你项目里的实际包 GUID")
    else:
        main()
