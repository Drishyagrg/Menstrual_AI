from django.shortcuts import render

# Create your views here.
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from .services import chatbot_response

@login_required
def chat(request):
    message = request.GET.get("message", "")
    reply = chatbot_response(message, request.user)
    return JsonResponse({"reply": reply})