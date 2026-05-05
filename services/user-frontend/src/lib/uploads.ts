// Phase 4 D-08: 25 MB cap; PNG/JPEG/WEBP/PDF allowlist (server enforces).
export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

export const IMAGE_ATTACHMENT_ACCEPT: Record<string, string[]> = {
  "image/*": [".png", ".jpg", ".jpeg", ".webp"],
  "application/pdf": [".pdf"],
};
