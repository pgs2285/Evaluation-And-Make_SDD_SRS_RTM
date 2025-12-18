import os
import openai

# Poe API 키 설정
openai_api_key = os.getenv('POE_API_KEY')
POE_API_KEY = openai_api_key
client = openai.OpenAI(
    api_key=POE_API_KEY,
    base_url="https://api.poe.com/v1",
)
        
def call_ai_api(system_prompt, user_query, model_name = "GPT-4o"):
    try:
        response = client.chat.completions.create(
            model= model_name, #"grok-4.1-fast-reasoning", # Poe API 모델 선택
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_query}
            ],
            temperature=0.1 # 낮은 온도로 일관성 있는 응답 생성
        )
        return response.choices[0].message.content.strip()
    
    except Exception as e:
        print(f"   [API Error] {e}")
        return None