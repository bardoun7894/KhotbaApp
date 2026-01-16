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
        self, title_ar: str, text_ar: str, target_languages: List[str], job_id: str = None
    ) -> Dict:
        """
        Process Arabic khutba text to generate summary and translations.
        
        Args:
            job_id: Optional ID for tracking progress
        """
        from src.services.progress_service import progress_service
        
        languages_str = ", ".join(
            [LANGUAGE_NAMES.get(lang, lang) for lang in target_languages if lang != "ar"]
        )

        if job_id:
            progress_service.update_progress(job_id, "Preparing AI instructions...", percent=10)

        prompt = f"""أنت مترجم محترف متخصص في ترجمة خطب الجمعة الإسلامية.

المطلوب:
1. تلخيص الخطبة التالية بالعربية في **10 نقاط رئيسية** (Top 10 Key Points) بشكل قائمة مرقمة.
2. ترجمة العنوان والملخص (النقاط العشرة) والنص الكامل إلى اللغات التالية: {languages_str}

⚠️ مهم جداً - تعليمات التعامل مع الآيات القرآنية:
- 🛑 لا تترجم الآيات القرآنية أبداً إلى أي لغة أخرى.
- ✅ يجب وضع الآيات القرآنية بين قوسين مزدوجين `((...))` كما هي بالنص العربي الأصلي المشكول.
- مثال: إذا كان النص "قال الله تعالى: إِنَّ اللَّهَ ..."، في الترجمة يجب أن يكون: "Allah Almighty said: ((إِنَّ اللَّهَ وَمَلَائِكَتَهُ يُصَلُّونَ عَلَى النَّبِيِّ))".

⚠️ تعليمات عامة:
- الملخص يجب أن يكون عبارة عن 10 نقاط رئيسية تغطي كامل الخطبة.
- يجب ترجمة النص الكامل بالكامل من البداية إلى النهاية (ما عدا الآيات القرآنية).
- لا تختصر أو تحذف أي جزء من النص مهما كان طويلاً.

عنوان الخطبة:
{title_ar}

نص الخطبة الكامل:
{text_ar}

أرجع النتيجة بتنسيق JSON فقط:
{{
    "summary_ar": "1. نقطة 1\n2. نقطة 2...",
    "translations": {{
        "language_code": {{
            "title": "العنوان المترجم",
            "summary": "الملخص المترجم (10 نقاط)",
            "full_text": "النص الكامل المترجم - مع الحفاظ على الآيات القرآنية بالعربية بين ((...))"
        }}
    }}
}}

ملاحظات:
- language_code هو رمز اللغة مثل en, ur, tl, id, ml
- حافظ على المعنى الديني والروحي في الترجمة
- الترجمة يجب أن تكون طبيعية وسلسة في اللغة الهدف
- تأكد من ترجمة النص الكامل بدون حذف أي جزء
- تذكر: الآيات القرآنية تبقى بالعربية دائماً محاطة بـ ((...))
"""
        
        if job_id:
            progress_service.update_progress(job_id, "Sending to AI (this may take 30-60 seconds)...", percent=20)

        try:
            response = await self.client.chat.completions.create(
                model="gpt-5-mini",
                messages=[
                    {
                        "role": "system",
                        "content": """أنت مترجم محترف متخصص في خطب الجمعة الإسلامية.

⛔ قواعد صارمة - يجب الالتزام بها:
1. أرجع JSON فقط بالهيكل المحدد في رسالة المستخدم - لا تغير الهيكل أبداً.
2. لا تختلق أو تضف أي معلومات غير موجودة في النص الأصلي.
3. لا تترجم الآيات القرآنية - اتركها بالعربية كما هي.
4. ترجم النص كاملاً حرفياً بدون حذف أو اختصار أو إضافة.
5. لا تضف تعليقات أو شرح خارج JSON.

✅ المخرج المطلوب: JSON صالح فقط بالهيكل المحدد.""",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=16000,
            )

            if job_id:
                progress_service.update_progress(job_id, "Processing AI response...", percent=90)

            result = json.loads(response.choices[0].message.content)
            return result
            
        except Exception as e:
            if job_id:
                progress_service.fail_job(job_id, str(e))
            raise e
