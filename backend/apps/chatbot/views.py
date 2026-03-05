from django.http import JsonResponse
from core.decorators import api_login_required
from .services import chatbot_response, save_chat_message, detect_intent


@api_login_required
def chat(request):
    """
    Chatbot endpoint — Section 4.10 (Upgraded).
    GET: ?message=<user query>

    Pipeline:
      1. Detect intent + confidence score via TF-IDF n-gram engine
      2. Generate response (emergency check → boundary → NLP → FAQ → fallback)
      3. Persist to ChatMessage with intent + confidence_score for analytics
    """
    message = request.GET.get("message", "").strip()
    if not message:
        return JsonResponse({"error": "No message provided."}, status=400)

    # Detect intent + score before generating response
    intent, score = detect_intent(message)

    # Generate full response (all upgrade layers applied inside)
    reply = chatbot_response(message, request.user)

    # Persist with confidence score for future analytics
    save_chat_message(
        request.user.userprofile,
        message,
        reply,
        intent=intent,
        confidence_score=score if score > 0 else None,
    )

    return JsonResponse({
        "reply": reply,
        "intent": intent,          # optional: useful for frontend debug mode
        "confidence": score,       # optional: useful for frontend debug mode
    })