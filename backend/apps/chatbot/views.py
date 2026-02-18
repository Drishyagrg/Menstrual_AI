from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from .services import chatbot_response, save_chat_message


@login_required
def chat(request):
    """
    Chatbot endpoint — Section 4.10.
    GET: ?message=<user query>
    Saves chat history to DB (ChatMessage model).
    """
    message = request.GET.get("message", "").strip()
    if not message:
        return JsonResponse({"error": "No message provided."}, status=400)

    reply = chatbot_response(message, request.user)

    # Persist to ChatMessage table (ER diagram)
    save_chat_message(request.user.userprofile, message, reply)

    return JsonResponse({"reply": reply})