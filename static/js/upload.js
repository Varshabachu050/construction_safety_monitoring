const form = document.getElementById("uploadForm");

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = document.getElementById("message");
  const progress = document.getElementById("uploadProgress");
  const button = form.querySelector("button");
  const data = new FormData(form);
  data.append("use_zones", document.getElementById("useZones").checked ? "1" : "0");

  message.textContent = "";
  progress.hidden = false;
  button.disabled = true;

  const request = new XMLHttpRequest();
  request.open("POST", `/api/upload/${form.dataset.type}`);
  request.upload.onprogress = (e) => { progress.value = (e.loaded / e.total) * 100; };
  const fail = (text) => {
    message.textContent = text;
    progress.hidden = true;
    button.disabled = false;
  };
  request.onload = () => {
    let reply = {};
    try { reply = JSON.parse(request.responseText); } catch (e) { /* not JSON */ }
    if (request.status === 202) location.href = `/monitoring/${reply.id}`;
    else fail(reply.error || "Upload failed");
  };
  request.onerror = () => fail("Could not reach the server");
  request.send(data);
});
