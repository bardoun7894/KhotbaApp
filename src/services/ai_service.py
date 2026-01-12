import json
import httpx
from typing import Dict, List
from openai import AsyncOpenAI

from src.config import OPENAI_API_KEY, LANGUAGE_NAMES


class AIService:
    def __init__(self):
        # Create httpx client without proxies
        http_client = httpx.AsyncClient()
        self.client = AsyncOpenAI(api_key=OPENAI_API_KEY, http_client=http_client)

    async def process_khutba(
        self, title_ar: str, text_ar: str, target_languages: List[str]
    ) -> Dict:
        """
        Process Arabic khutba text to generate summary and translations.
        Single API call for both summarization and translation.

        Returns:
            {
                "summary_ar": "Arabic summary...",
                "translations": {
                    "en": {"title": "...", "summary": "...", "full_text": "..."},
                    "ur": {"title": "...", "summary": "...", "full_text": "..."},
                }
            }
        """
        languages_str = ", ".join(
            [LANGUAGE_NAMES.get(lang, lang) for lang in target_languages if lang != "ar"]
        )

        prompt = f"""أنت مترجم محترف متخصص في ترجمة خطب الجمعة الإسلامية.

المطلوب:
1. تلخيص الخطبة التالية بالعربية في فقرة واحدة موجزة (3-5 جمل)
2. ترجمة العنوان والملخص والنص الكامل إلى اللغات التالية: {languages_str}

⚠️ مهم جداً:
- يجب ترجمة النص الكامل بالكامل من البداية إلى النهاية
- لا تختصر أو تحذف أي جزء من النص مهما كان طويلاً
- ترجم كل فقرة وكل جملة بدون استثناء

عنوان الخطبة:
{title_ar}

نص الخطبة الكامل:
{text_ar}

أرجع النتيجة بتنسيق JSON فقط:
{{
    "summary_ar": "الملخص العربي هنا",
    "translations": {{
        "language_code": {{
            "title": "العنوان المترجم",
            "summary": "الملخص المترجم",
            "full_text": "النص الكامل المترجم - يجب أن يحتوي على ترجمة كاملة لكل النص"
        }}
    }}
}}

ملاحظات:
- language_code هو رمز اللغة مثل en, ur, fr
- حافظ على المعنى الديني والروحي في الترجمة
- الترجمة يجب أن تكون طبيعية وسلسة في اللغة الهدف
- تأكد من ترجمة النص الكامل بدون حذف أي جزء
"""

        response = await self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "أنت مترجم محترف متخصص في النصوص الدينية الإسلامية. يجب عليك ترجمة النص الكامل بدون اختصار أو حذف أي جزء. أرجع JSON فقط.",
                },
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
            max_tokens=16000,  # Allow longer responses for complete translations
        )

        result = json.loads(response.choices[0].message.content)
        return result
