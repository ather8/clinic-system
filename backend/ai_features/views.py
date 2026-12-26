from django.conf import settings
from PIL import Image
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .limits import allow_ai_request
from .services import AIError, extract_text, generate_summary, chat_reply, extract_department_suggestion
from django.shortcuts import get_object_or_404
from .models import ChatSession, ChatMessage
from .serializers import ChatSessionSerializer
import logging

logger = logging.getLogger(__name__)


MAX_UPLOAD_BYTES = 4 * 1024 * 1024
MAX_REPORT_CHARS = 10000
MAX_MESSAGE_CHARS = 2000


def error(detail, code):
    return Response({'detail': detail}, status=code)


def limit_reached():
    return error("Today's AI limit for this demo has been reached. Please try again tomorrow.", 429)


def ai_failed(e):
    logger.error(f'AI request failed: {e}')  # full detail goes to server logs, not the user
    if e.status_code == 429:
        return error(str(e), 429)
    return error("We couldn't reach the AI assistant right now. Please try again in a moment.", 502)


class OCRExtractView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return Response({'detail': 'No file provided.'}, status=status.HTTP_400_BAD_REQUEST)

        if file.size > MAX_UPLOAD_BYTES:
            return error('Please upload an image smaller than 4 MB.', 413)
        if not settings.FREEMODEL_API_KEY:
            return error('AI text extraction is not configured.', 503)
        if not allow_ai_request(request.user):
            return limit_reached()

        try:
            text = extract_text(file)
        except AIError as e:
            return ai_failed(e)
        except (OSError, ValueError, Image.DecompressionBombError):
            return error("That file couldn't be read as an image.", 400)

        return Response({'extracted_text': text})


class SummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        report_text = request.data.get('report_text', '').strip()
        if not report_text:
            return Response({'detail': 'report_text is required.'}, status=status.HTTP_400_BAD_REQUEST)

        if not settings.FREEMODEL_API_KEY:
            return Response({'detail': 'AI summarization is not configured.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        if len(report_text) > MAX_REPORT_CHARS:
            return error(f'Please keep the report under {MAX_REPORT_CHARS} characters.', 400)
        if not allow_ai_request(request.user):
            return limit_reached()

        try:
            summary = generate_summary(report_text)
        except AIError as e:
            return ai_failed(e)

        return Response({'summary': summary})


class ChatSessionListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = ChatSession.objects.filter(user=request.user)
        return Response(ChatSessionSerializer(sessions, many=True).data)

    def post(self, request):
        session = ChatSession.objects.create(user=request.user)
        return Response(ChatSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class ChatMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)

        user_text = request.data.get('message', '').strip()
        if not user_text:
            return Response({'detail': 'message is required.'}, status=status.HTTP_400_BAD_REQUEST)

        if not settings.FREEMODEL_API_KEY:
            return Response({'detail': 'AI chatbot is not configured.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        if len(user_text) > MAX_MESSAGE_CHARS:
            return error(f'Please keep messages under {MAX_MESSAGE_CHARS} characters.', 400)
        if not allow_ai_request(request.user):
            return limit_reached()

        ChatMessage.objects.create(session=session, role='user', content=user_text)

        history = list(session.messages.values('role', 'content'))

        try:
            reply_text = chat_reply(history)
        except AIError as e:
            return ai_failed(e)

        ChatMessage.objects.create(session=session, role='assistant', content=reply_text)

        dept = extract_department_suggestion(reply_text)
        if dept:
            session.department_suggestion = dept
        session.save()  # bumps updated_at regardless, for session "freshness" tracking

        return Response(ChatSessionSerializer(session).data)