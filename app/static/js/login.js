// Login screen – logic for index.html
// Technicians, pickers and warehouse staff go straight to their screen. Admins choose: dashboard or admin portal.
const $ = (id) => document.getElementById(id);
const next = new URLSearchParams(location.search).get("next");

function goOn(user) {
  if (user.role !== "admin") {
    location.href = next && next !== "/" ? next : RDS.homeFor(user);
    return;
  }
  $("login-form").hidden = true;
  $("choose").hidden = false;
  $("hello").textContent = `Hi ${user.name}, where do you want to go?`;
}

async function login(username, password) {
  const res = await RDS.api("/api/login", { method: "POST", body: { username, password } });
  RDS.store.set("token", res.token);
  RDS.store.set("user", JSON.stringify(res.user));
  goOn(res.user);
}

$("login-form").onsubmit = (e) => {
  e.preventDefault();
  login($("username").value, $("password").value).catch(() => {});
};
document.querySelectorAll("[data-u]").forEach((b) => (b.onclick = () => {
  $("username").value = b.dataset.u;
  $("password").value = "demo";
  login(b.dataset.u, "demo").catch(() => {});
}));
$("switch").onclick = (e) => { e.preventDefault(); RDS.logout(); };

// Already logged in? Check the session is still valid and carry on.
if (RDS.token()) {
  RDS.api("/api/me").then((u) => { RDS.store.set("user", JSON.stringify(u)); goOn(u); }).catch(() => {});
}
