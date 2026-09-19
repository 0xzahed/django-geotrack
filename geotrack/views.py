from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LoginHistory
from .serializers import LoginHistorySerializer


class MyLoginHistoryView(ListAPIView):
    """
    GET /api/geotrack/login-history/
    Returns the authenticated user's own login history, most recent first.
    """

    serializer_class = LoginHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return LoginHistory.objects.filter(user=self.request.user)


class MyLatestLoginLocationView(APIView):
    """
    GET /api/geotrack/latest-location/
    Returns just the most recent login's location for the authenticated user —
    handy for showing "You're logging in from Dhaka, Bangladesh" style messages.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        latest = (
            LoginHistory.objects.filter(user=request.user)
            .order_by("-created_at")
            .first()
        )
        if not latest:
            return Response({"detail": "No login history yet."}, status=404)
        return Response(LoginHistorySerializer(latest).data)
