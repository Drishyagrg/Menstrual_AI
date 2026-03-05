from django.http import JsonResponse
from core.decorators import api_login_required
from .services import chatbot_response, save_chat_message, detect_intent


@api_login_required
def chat(request):
    """
    Chatbot endpoint — Section 4.10.
    GET: ?message=<user query>
    Saves chat history to DB (ChatMessage model) with detected intent.
    """
    message = request.GET.get("message", "").strip()
    if not message:
        return JsonResponse({"error": "No message provided."}, status=400)

    # Detect intent separately so we can persist it
    intent, score = detect_intent(message)

    reply = chatbot_response(message, request.user)

    # Persist to ChatMessage table with intent for conversational context
    save_chat_message(request.user.userprofile, message, reply, intent=intent)

    return JsonResponse({"reply": reply})