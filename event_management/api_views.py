from django.db.models import Q
from django.db.models.deletion import ProtectedError
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Event
from .permissions import can_manage_event, can_manage_events
from .serializers import EventSerializer
from .location import LocationSearchError, search_locations


class EventPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.method in permissions.SAFE_METHODS or can_manage_events(request.user)
        )

    def has_object_permission(self, request, view, obj):
        return request.method in permissions.SAFE_METHODS or can_manage_event(request.user, obj)


class EventPagination(PageNumberPagination):
    page_size = 12


class EventLocationAPIView(APIView):
    def get(self, request):
        if not can_manage_events(request.user):
            raise PermissionDenied("Hanya EO atau superuser yang boleh mencari lokasi acara.")
        try:
            results = search_locations(request.query_params.get("q", ""))
        except LocationSearchError as exc:
            headers = {"Cache-Control": "no-store"}
            if exc.retry_after is not None:
                headers["Retry-After"] = str(exc.retry_after)
            return Response({"detail": str(exc)}, status=exc.status, headers=headers)
        return Response({"results": results}, headers={"Cache-Control": "no-store"})


class EventListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = EventSerializer
    permission_classes = [EventPermission]
    pagination_class = EventPagination

    def get_queryset(self):
        events = Event.objects.select_related("created_by")
        query = self.request.query_params.get("q", "").strip()
        if query:
            events = events.filter(Q(name__icontains=query) | Q(location__icontains=query))
        return events

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class EventDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Event.objects.select_related("created_by")
    serializer_class = EventSerializer
    permission_classes = [EventPermission]

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise serializers.ValidationError(
                {"detail": "Acara tidak bisa dihapus karena sudah memiliki laporan."}
            )
