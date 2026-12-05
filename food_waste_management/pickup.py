from django.utils import timezone

from discovery_dashboard.models import PickupClaim
from .models import ReviewTransitionError


def decide_pickup(claim, *, approve):
    # Compare and update together so two staff members cannot decide twice.
    pending = PickupClaim.objects.filter(pk=claim.pk, status=PickupClaim.Status.REVIEW)
    eligible = pending.exclude(proof_photo="").exclude(proof_photo__isnull=True) if approve else pending
    updated = eligible.update(
        status=PickupClaim.Status.SUCCESS if approve else PickupClaim.Status.REJECTED,
        completed_at=timezone.now() if approve else None,
    )
    if not updated:
        if approve and pending.exists():
            raise ReviewTransitionError("Foto bukti pengambilan belum tersedia.")
        raise ReviewTransitionError("Pengambilan ini tidak sedang menunggu verifikasi.")
    if approve:
        return "Pengambilan disetujui. Makanan sekarang NOT AVAILABLE."
    return "Bukti pengambilan ditolak. Makanan dapat tersedia kembali."
