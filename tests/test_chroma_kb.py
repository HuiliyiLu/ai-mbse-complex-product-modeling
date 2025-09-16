# 文件名: src/eval_recall.py
import os
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

# === 配置 ===
DB_DIRECTORY = "./chroma_kb"
EMBEDDING_MODEL_PATH = "./models/bge_model"

# === 定义人工测试集（10个 query + 目标答案关键字） ===
# gold_keywords 表示我们人工预期应该出现在返回文本里的关键字
test_queries = [
    {"query": "system must stop within 500 ms", "gold_keywords": ["500毫秒", "紧急停止", "REQ-02"]},
    {"query": "which component cuts power to the robot", "gold_keywords": ["安全继电器", "断电"]},
    {"query": "how does the system reset after emergency stop", "gold_keywords": ["复位", "操作员界面面板"]},
    {"query": "monitor dangerous area for human entry", "gold_keywords": ["危险区域监控", "REQ-01"]},
    {"query": "what shows red state to operator", "gold_keywords": ["状态指示", "操作员界面面板"]},
    {"query": "relationship between REQ-04 and REQ-02", "gold_keywords": ["细化", "refine", "REQ-04", "REQ-02"]},
    {"query": "who sends stop signal when worker enters zone", "gold_keywords": ["激光扫描仪", "危险区域入侵"]},
    {"query": "which component decides safety logic", "gold_keywords": ["安全PLC"]},
    {"query": "how many system states displayed", "gold_keywords": ["三种状态", "绿色", "黄色", "红色"]},
    {"query": "manual reset requirement", "gold_keywords": ["REQ-05", "手动复位"]}
]

def main():
    # === 加载 embedding 和数据库 ===
    embedding_model = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_PATH, model_kwargs={"device": "cpu"})
    db = Chroma(persist_directory=DB_DIRECTORY, embedding_function=embedding_model)

    retriever = db.as_retriever(search_kwargs={"k": 3})

    total = len(test_queries)
    hit = 0

    print("\n=== 开始 Recall@3 评估 ===\n")

    for i, item in enumerate(test_queries, start=1):
        query = item["query"]
        gold_keywords = item["gold_keywords"]

        docs = retriever.get_relevant_documents(query)
        retrieved_text = " ".join([d.page_content for d in docs])

        # 检查是否命中任意 gold keyword
        success = any(keyword in retrieved_text for keyword in gold_keywords)

        print(f"[Q{i}] {query}")
        print(f"  预期关键词: {gold_keywords}")
        print(f"  命中结果: {'✅' if success else '❌'}")
        print(f"  Top-3 结果摘要: {retrieved_text[:200]}...\n")

        if success:
            hit += 1

    recall_at_3 = hit / total
    print(f"=== Recall@3 = {recall_at_3:.2f} ({hit}/{total}) ===")

if __name__ == "__main__":
    main()
