// refresh the status of queued and running analyses
const jobs = document.querySelectorAll("[data-job]");

async function checkJobs() {
  let running = false;
  for (const element of jobs) {
    const job = await (await fetch(`/api/videos/${element.dataset.job}`)).json();
    if (job.status === "completed" || job.status === "failed") {
      location.reload();
      return;
    }
    running = true;
    element.querySelector(".job-status").textContent = `${job.status} ${job.progress}%`;
    const bar = element.querySelector("progress");
    if (bar) bar.value = job.progress;
  }
  if (running) setTimeout(checkJobs, 2000);
}

if (jobs.length) checkJobs();
