const settingsForm = document.getElementById("settingsForm");
settingsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = document.getElementById("settingsMessage");
  try {
    await sendJson("/api/settings", "POST", Object.fromEntries(new FormData(settingsForm)));
    location.reload();
  } catch (error) {
    message.textContent = error.message;
    message.className = "error";
  }
});

const canvas = document.getElementById("zoneCanvas");
const context = canvas.getContext("2d");
const pointsInput = document.getElementById("zonePoints");
const zoneMessage = document.getElementById("zoneMessage");
let background = null;
let points = [];
let zones = [];

function drawPolygon(list, colour) {
  if (!list.length) return;
  context.strokeStyle = context.fillStyle = colour;
  context.lineWidth = 2;
  context.beginPath();
  list.forEach(([x, y], i) => context[i ? "lineTo" : "moveTo"](x * canvas.width, y * canvas.height));
  if (list.length > 2) context.closePath();
  context.stroke();
  list.forEach(([x, y]) => context.fillRect(x * canvas.width - 3, y * canvas.height - 3, 6, 6));
}

function redraw() {
  context.clearRect(0, 0, canvas.width, canvas.height);
  if (background) context.drawImage(background, 0, 0, canvas.width, canvas.height);
  zones.filter((z) => z.is_active).forEach((z) => drawPolygon(z.points, "#e07a1f"));
  drawPolygon(points, "#1d5c96");
}

function showBackground(source) {
  const image = new Image();
  image.onload = () => {
    background = image;
    canvas.height = Math.round(canvas.width * image.height / image.width);
    redraw();
  };
  image.src = source;
}

document.getElementById("zoneSource").addEventListener("change", (e) => {
  if (e.target.value) showBackground(`/api/videos/${e.target.value}/frame`);
});
document.getElementById("zoneImage").addEventListener("change", (e) => {
  if (e.target.files[0]) showBackground(URL.createObjectURL(e.target.files[0]));
});

canvas.addEventListener("click", (e) => {
  const box = canvas.getBoundingClientRect();
  const clamp = (v) => Math.min(Math.max(v, 0), 1);
  points.push([clamp((e.clientX - box.left) / box.width), clamp((e.clientY - box.top) / box.height)]);
  pointsInput.value = points.map((p) => p.map((v) => v.toFixed(3)).join(",")).join(" ");
  redraw();
});

pointsInput.addEventListener("input", () => {
  points = pointsInput.value.trim().split(/\s+/)
    .map((pair) => pair.split(",").map(Number))
    .filter((p) => p.length === 2 && p.every(Number.isFinite));
  redraw();
});

document.getElementById("clearZone").addEventListener("click", () => {
  points = [];
  pointsInput.value = "";
  redraw();
});

document.getElementById("saveZone").addEventListener("click", async () => {
  try {
    await sendJson("/api/zones", "POST", { name: document.getElementById("zoneName").value, points });
    zoneMessage.textContent = "";
    points = [];
    pointsInput.value = "";
    document.getElementById("zoneName").value = "";
    loadZones();
  } catch (error) {
    zoneMessage.textContent = error.message;
  }
});

function zoneButton(text, action) {
  const button = document.createElement("button");
  button.className = "link";
  button.textContent = text;
  button.addEventListener("click", async () => { await action(); loadZones(); });
  return button;
}

async function loadZones() {
  zones = await (await fetch("/api/zones")).json();
  const list = document.getElementById("zoneList");
  list.replaceChildren(...zones.map((zone) => {
    const item = document.createElement("li");
    item.append(`${zone.name} (${zone.points.length} points, ${zone.is_active ? "active" : "off"})`,
      zoneButton(zone.is_active ? "Turn off" : "Turn on",
        () => sendJson(`/api/zones/${zone.id}`, "PATCH", { is_active: !zone.is_active })),
      zoneButton("Delete", () => sendJson(`/api/zones/${zone.id}`, "DELETE")));
    return item;
  }));
  redraw();
}

loadZones();
