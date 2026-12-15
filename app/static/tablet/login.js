// Technician tablet login. Sends client "tablet", so the server refuses admins, pickers and warehouse staff.
const $ = (id) => document.getElementById(id);

async function login(username, password) {
  $("err").hidden = true;
  const res = await fetch("/api/login", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password, client: "tablet" }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { $("err").textContent = data.detail || "Could not log in"; $("err").hidden = false; return; }
  RDS.store.set("token", data.token);
  RDS.store.set("user", JSON.stringify(data.user));
  location.href = "/tablet/app.html";
}

$("login-form").onsubmit = (e) => { e.preventDefault(); login($("username").value, $("password").value); };
document.querySelectorAll("[data-u]").forEach((b) => (b.onclick = () => {
  $("username").value = b.dataset.u; $("password").value = "demo"; login(b.dataset.u, "demo");
}));

// Already logged in on this tablet? Go straight to the app.
if (RDS.token() && RDS.user()?.role === "technician") {
  RDS.api("/api/me").then(() => (location.href = "/tablet/app.html")).catch(() => {});
}
