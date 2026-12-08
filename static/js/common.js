async function sendJson(url, method, body) {
  const response = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

document.querySelectorAll("[data-delete]").forEach((button) => {
  button.addEventListener("click", async () => {
    if (!confirm("Delete this record permanently?")) return;
    try {
      await sendJson(button.dataset.delete, "DELETE");
      if (button.dataset.next) location.href = button.dataset.next;
      else location.reload();
    } catch (error) {
      alert(error.message);
    }
  });
});

document.querySelectorAll("[data-read]").forEach((button) => {
  button.addEventListener("click", async () => {
    await sendJson(`/api/notifications/${button.dataset.read}/read`, "POST");
    location.reload();
  });
});

const statusSelect = document.getElementById("statusSelect");
if (statusSelect) {
  statusSelect.addEventListener("change", async () => {
    await sendJson(`/api/incidents/${statusSelect.dataset.id}`, "PATCH", { status: statusSelect.value });
  });
}
