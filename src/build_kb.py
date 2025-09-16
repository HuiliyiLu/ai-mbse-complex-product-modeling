import os
import shutil
from langchain_community.document_loaders import TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter

SOURCE_DIRECTORY = "./kb_sources"
DB_DIRECTORY = "./chroma_db"
EMBEDDING_MODEL_PATH = "./models/bge_model"

def build_unified_knowledge_base():
    print("="*50)
    print("统一知识库构建流程启动")
    print("="*50)

    all_chunks = []

    if not os.path.isdir(SOURCE_DIRECTORY):
        print(f"❌ 找不到源文件夹 '{SOURCE_DIRECTORY}'。")
        return None

    for filename in os.listdir(SOURCE_DIRECTORY):
        if filename.endswith(".md"):
            file_path = os.path.join(SOURCE_DIRECTORY, filename)
            print(f"\n--- 正在处理: {file_path} ---")
            loader = TextLoader(file_path, encoding="utf-8")
            documents = loader.load()
            splitter = RecursiveCharacterTextSplitter(chunk_size=1024, chunk_overlap=150)
            chunks = splitter.split_documents(documents)
            all_chunks.extend(chunks)
            print(f"✅ 生成 {len(chunks)} 个知识块。")

    if not all_chunks:
        print("❌ 未生成任何知识块。")
        return None

    print("\n--- 正在加载嵌入模型并构建数据库 ---")
    embedding_model = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_PATH, model_kwargs={"device": "cpu"})

    if os.path.exists(DB_DIRECTORY):
        shutil.rmtree(DB_DIRECTORY)

    # --- 新接口：直接用 from_documents() 并指定 embedding ---
    db = Chroma.from_documents(
        documents=all_chunks,
        embedding=embedding_model,  # 修改这里
        persist_directory=DB_DIRECTORY
    )

    print("\n🎉 统一知识库构建完成！")
    return db

if __name__ == "__main__":
    build_unified_knowledge_base()
