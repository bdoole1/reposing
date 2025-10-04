const API = (location.hostname === "localhost" || location.hostname === "127.0.0.1")
  ? "http://localhost:8787"
  : `http://${location.hostname}:8787`; // helpful when testing on phone via LAN IP

const createForm = document.getElementById("createForm");
const planOut = document.getElementById("planOut");
const planSection = document.getElementById("planSection");
const timelineEl = document.getElementById("timeline");
const vendorForm = document.getElementById("vendorForm");
const vendorResults = document.getElementById("vendorResults");

let currentPlan = null;

createForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const fd = new FormData(createForm);
    const payload = {
      client_name: fd.get("client_name"),
      contact_email: fd.get("contact_email") || null,
      location: { city: fd.get("city") || null, country: "Ireland", lat: null, lon: null },
      religion: fd.get("religion") || null,
      style: fd.get("style") || null,
      disposition: fd.get("disposition"),
      budget_eur: fd.get("budget_eur") ? Number(fd.get("budget_eur")) : null,
      wants_flowers: fd.get("wants_flowers") === "on",
      wants_music: fd.get("wants_music") === "on",
      wants_printed_booklets: fd.get("wants_printed_booklets") === "on",
      wants_transport: fd.get("wants_transport") === "on",
    };
    const res = await fetch(`${API}/plans`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) {
      const t = await res.text();
      throw new Error(`Server error ${res.status}: ${t}`);
    }
    currentPlan = await res.json();
    planOut.textContent = JSON.stringify(currentPlan, null, 2);
    planSection.classList.remove("hidden");
    await refreshTimeline();
  } catch (err) {
    console.error(err);
    alert(`Create failed: ${err.message}. Is the backend reachable at ${API}?`);
  }
});

async function refreshTimeline() {
  if (!currentPlan) return;
  try {
    const res = await fetch(`${API}/plans/${currentPlan.id}/timeline`);
    if (!res.ok) throw new Error(`Timeline error ${res.status}`);
    const data = await res.json();
    timelineEl.innerHTML = "";
    data.tasks.forEach(t => {
      const li = document.createElement("li");
      li.innerHTML = `<strong>[${t.status}]</strong> ${t.title} <em>(${t.category})</em>`;
      timelineEl.appendChild(li);
    });
  } catch (err) {
    console.error(err);
    alert(`Timeline failed: ${err.message}`);
  }
}
document.getElementById("refreshTimeline").addEventListener("click", refreshTimeline);

vendorForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!currentPlan) return alert("Create a plan first");
  try {
    const fd = new FormData(vendorForm);
    const payload = {
      type: fd.get("type"),
      near_lat: Number(fd.get("lat")),
      near_lon: Number(fd.get("lon")),
      limit: Number(fd.get("limit")),
    };
    const res = await fetch(`${API}/plans/${currentPlan.id}/vendors/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`Vendor search error ${res.status}`);
    const data = await res.json();
    vendorResults.innerHTML = "";
    data.results.forEach(v => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.textContent = "Contact";
      btn.addEventListener("click", async () => {
        try {
          const message = prompt(`Message to ${v.name}?`, "Hello, we need your services for a funeral arrangement.");
          const cRes = await fetch(`${API}/plans/${currentPlan.id}/vendors/contact`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ vendor_id: v.id, message })
          });
          if (!cRes.ok) throw new Error(`Contact error ${cRes.status}`);
          const cData = await cRes.json();
          alert("Wrote message to outbox: " + cData.written);
        } catch (err) {
          console.error(err);
          alert(`Contact failed: ${err.message}`);
        }
      });
      li.innerHTML = `<strong>${v.name}</strong> — ${v.type} ${v.distance_km ? `(${v.distance_km.toFixed(1)} km)` : ""}<br><small>${v.phone || ""}</small> `;
      li.appendChild(btn);
      vendorResults.appendChild(li);
    });
  } catch (err) {
    console.error(err);
    alert(`Search failed: ${err.message}`);
  }
});
