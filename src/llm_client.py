# 文件: src/llm_client.py
from typing import Any
import json

class LLMClient:
    def __init__(self, provider="ollama", model="llama3"):
        """
        provider: "ollama" 或 "openai"
        model: 模型名称，例如 "llama3" 或 "gpt-4o-mini"
        """
        self.provider = provider
        self.model = model

        if provider == "openai":
            from openai import OpenAI
            self.client = OpenAI()
        elif provider == "ollama":
            from langchain_community.llms import Ollama
            self.client = Ollama(model=model)
        else:
            raise ValueError(f"Unknown provider: {provider}")

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """
        输入 system + user 提示，返回 LLM 的 JSON 输出字符串
        """
        if self.provider == "openai":
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            return completion.choices[0].message.content

        elif self.provider == "ollama":
            # Ollama 没有 role/message 概念，只能拼接提示
            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            result = self.client.invoke(full_prompt)
            return result
