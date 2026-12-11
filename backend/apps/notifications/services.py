"""Multilingual simulated call/SMS script builders and WebSocket broadcast helpers."""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer


def broadcast_to_user(user_id: int, payload: dict):
    try:
        layer = get_channel_layer()
        if layer:
            async_to_sync(layer.group_send)(
                f"user_{user_id}",
                {"type": "broadcast_event", "payload": payload},
            )
    except Exception:
        pass


def broadcast_to_journey(journey_id: int, payload: dict):
    try:
        layer = get_channel_layer()
        if layer:
            async_to_sync(layer.group_send)(
                f"journey_{journey_id}",
                {"type": "broadcast_event", "payload": payload},
            )
    except Exception:
        pass


STAGE_SCRIPTS = {
    "en": {
        "B_MINUS_4": "BusTripAlert alert: Bus {bus} is 4 stops away from your boarding stop {stop}. Please prepare to reach the stop.",
        "B_MINUS_3": "BusTripAlert alert: Bus {bus} is 3 stops away from {stop}.",
        "B_MINUS_2": "BusTripAlert alert: Bus {bus} is 2 stops away from {stop}. Please head towards your boarding point.",
        "B_MINUS_1": "BusTripAlert urgent alert: Bus {bus} is just 1 stop away from {stop}.",
        "B_AT_STOP": "BusTripAlert alert: Bus {bus} has arrived at your boarding stop {stop}. Confirm if you are in the bus.",
        "B_PLUS_1": "BusTripAlert check: Bus {bus} is now 1 stop past {stop}. Did you board? Confirm I AM IN THE BUS or I AM COMING.",
        "B_PLUS_2": "BusTripAlert check: Bus {bus} is 2 stops past {stop}. Please update your boarding status.",
        "B_PLUS_3": "BusTripAlert check: Bus {bus} is 3 stops past {stop}. Tap I MISSED THE BUS if you need travel assistance.",
        "B_PLUS_4": "BusTripAlert final boarding check: Bus {bus} is 4 stops past {stop}. Boarding reminders will conclude after this stage.",
        "D_3KM": "BusTripAlert destination alert: Your bus {bus} is within 3 kilometers of your destination {stop}. Please get ready.",
        "D_2KM": "BusTripAlert destination alert: Your bus {bus} is within 2 kilometers of {stop}. Collect your belongings.",
        "D_AT_STOP": "BusTripAlert arrival: You have arrived at your destination {stop}. Thank you for travelling with BusTripAlert.",
    },
    "te": {
        "B_MINUS_4": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు మీ బోర్డింగ్ స్టాప్ {stop} నుండి 4 స్టాప్‌ల దూరంలో ఉంది. సిద్ధంగా ఉండండి.",
        "B_MINUS_3": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు {stop} నుండి 3 స్టాప్‌ల దూరంలో ఉంది.",
        "B_MINUS_2": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు {stop} నుండి 2 స్టాప్‌ల దూరంలో ఉంది. దయచేసి స్టాప్ వద్దకు చేరుకోండి.",
        "B_MINUS_1": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు {stop} కు కేవలం 1 స్టాప్ దూరంలో ఉంది.",
        "B_AT_STOP": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు మీ స్టాప్ {stop} వద్దకు చేరుకుంది. మీరు బస్సులో ఉన్నట్లయితే నిర్ధారించండి.",
        "B_PLUS_1": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు {stop} దాటి 1 స్టాప్ ముందుకు వెళ్లింది. మీరు బస్సు ఎక్కారా?",
        "B_PLUS_2": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు {stop} దాటి 2 స్టాప్‌లు వెళ్లింది. మీ స్థితిని తెలియజేయండి.",
        "B_PLUS_3": "బస్ ట్రిప్ అలర్ట్: {bus} బస్సు {stop} దాటి 3 స్టాప్‌లు వెళ్లింది. బస్సు మిస్ అయితే సహాయం కోరండి.",
        "B_PLUS_4": "బస్ ట్రిప్ అలర్ట్ చివరి హెచ్చరిక: {bus} బస్సు {stop} దాటి 4 స్టాప్‌లు వెళ్లింది.",
        "D_3KM": "బస్ ట్రిప్ అలర్ట్ గమ్యస్థాన సూచన: మీ బస్సు {stop} నుండి 3 కిలోమీటర్ల దూరంలో ఉంది.",
        "D_2KM": "బస్ ట్రిప్ అలర్ట్ గమ్యస్థాన సూచన: మీ బస్సు {stop} నుండి 2 కిలోమీటర్ల దూరంలో ఉంది. సిద్ధంగా ఉండండి.",
        "D_AT_STOP": "బస్ ట్రిప్ అలర్ట్: మీరు మీ గమ్యస్థానం {stop} కు చేరుకున్నారు. ధన్యవాదాలు.",
    },
    "hi": {
        "B_MINUS_4": "बस ट्रिप अलर्ट: बस {bus} आपके बोर्डिंग स्टॉप {stop} से 4 स्टॉप दूर है। कृपया तैयार हो जाएं।",
        "B_MINUS_3": "बस ट्रिप अलर्ट: बस {bus} {stop} से 3 स्टॉप दूर है।",
        "B_MINUS_2": "बस ट्रिप अलर्ट: बस {bus} {stop} से 2 स्टॉप दूर है। कृपया स्टॉप पर पहुंचें।",
        "B_MINUS_1": "बस ट्रिप अलर्ट: बस {bus} आपके स्टॉप {stop} से बस 1 स्टॉप दूर है।",
        "B_AT_STOP": "बस ट्रिप अलर्ट: बस {bus} आपके स्टॉप {stop} पर पहुंच चुकी है। कृपया पुष्टि करें।",
        "B_PLUS_1": "बस ट्रिप अलर्ट: बस {bus} {stop} से 1 स्टॉप आगे निकल गई है। क्या आप बस में हैं?",
        "B_PLUS_2": "बस ट्रिप अलर्ट: बस {bus} {stop} से 2 स्टॉप आगे है। कृपया अपनी स्थिति बताएं।",
        "B_PLUS_3": "बस ट्रिप अलर्ट: बस {bus} {stop} से 3 स्टॉप आगे है। सहायता के लिए संपर्क करें।",
        "B_PLUS_4": "बस ट्रिप अलर्ट अंतिम सूचना: बस {bus} {stop} से 4 स्टॉप आगे निकल चुकी है।",
        "D_3KM": "बस ट्रिप अलर्ट गंतव्य सूचना: आपकी बस {stop} से 3 किलोमीटर दूर है।",
        "D_2KM": "बस ट्रिप अलर्ट गंतव्य सूचना: आपकी बस {stop} से 2 किलोमीटर दूर है। उतरने के लिए तैयार रहें।",
        "D_AT_STOP": "बस ट्रिप अलर्ट: आप अपने गंतव्य {stop} पर पहुंच गए हैं। यात्रा के लिए धन्यवाद।",
    },
    "ur": {
        "B_MINUS_4": "بس ٹرپ الرٹ: بس {bus} آپ کے اسٹاپ {stop} سے 4 اسٹاپ دور ہے۔ براہ کرم تیار رہیں۔",
        "B_MINUS_3": "بس ٹرپ الرٹ: بس {bus} {stop} سے 3 اسٹاپ دور ہے۔",
        "B_MINUS_2": "بس ٹرپ الرٹ: بس {bus} {stop} سے 2 اسٹاپ دور ہے۔ براہ کرم اسٹاپ پر پہنچیں۔",
        "B_MINUS_1": "بس ٹرپ الرٹ: بس {bus} آپ کے اسٹاپ {stop} سے صرف 1 اسٹاپ دور ہے۔",
        "B_AT_STOP": "بس ٹرپ الرٹ: بس {bus} آپ کے اسٹاپ {stop} پر پہنچ چکی ہے۔ براہ کرم تصدیق کریں۔",
        "B_PLUS_1": "بس ٹرپ الرٹ: بس {bus} {stop} سے 1 اسٹاپ آگے نکل گئی ہے۔ کیا آپ بس میں سوار ہیں؟",
        "B_PLUS_2": "بس ٹرپ الرٹ: بس {bus} {stop} سے 2 اسٹاپ آگے ہے۔ براہ کرم اپنی حالت بتائیں۔",
        "B_PLUS_3": "بس ٹرپ الرٹ: بس {bus} {stop} سے 3 اسٹاپ آگے ہے۔ مدد کے لیے رابطہ کریں۔",
        "B_PLUS_4": "بس ٹرپ الرٹ آخری اطلاع: بس {bus} {stop} سے 4 اسٹاپ آگے نکل چکی ہے۔",
        "D_3KM": "بس ٹرپ الرٹ منزل الرٹ: آپ کی بس منزل {stop} سے 3 کلومیٹر دور ہے۔",
        "D_2KM": "بس ٹرپ الرٹ منزل الرٹ: آپ کی بس منزل {stop} سے 2 کلومیٹر دور ہے۔ اترنے کے لیے تیار رہیں۔",
        "D_AT_STOP": "بس ٹرپ الرٹ: آپ اپنی منزل {stop} پر پہنچ چکے ہیں۔ سفر کا شکریہ۔",
    },
}


def format_stage_message(language: str, stage_code: str, bus_name: str, stop_name: str) -> str:
    lang_map = STAGE_SCRIPTS.get(language, STAGE_SCRIPTS["en"])
    template = lang_map.get(stage_code) or STAGE_SCRIPTS["en"].get(stage_code, "BusTripAlert journey update.")
    return template.format(bus=bus_name, stop=stop_name)
