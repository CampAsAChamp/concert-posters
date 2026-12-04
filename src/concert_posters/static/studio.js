const $ = (id) => document.getElementById(id);
let concerts = [],
  selected = null,
  token = null,
  busy = false;

async function api(url, body) {
  const options =
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        };
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}
function controls() {
  $("refresh").disabled = $("filter").disabled = busy;
  $("settings").querySelector("fieldset").disabled = busy || !selected;
  $("save").disabled = busy || !token || selected?.status === "Custom";
  for (const button of $("library").querySelectorAll("button")) button.disabled = busy;
}
async function run(action) {
  if (busy) return;
  busy = true;
  controls();
  try {
    await action();
  } catch (error) {
    $("message").textContent = error.message;
  } finally {
    busy = false;
    controls();
  }
}
function visible() {
  return concerts.filter((c) => $("filter").selectedIndex === 0 || c.status === "Missing");
}
function select(item) {
  selected = item || null;
  token = null;
  $("title").textContent = item?.artist || "Poster studio";
  $("filename").textContent = item?.label || "";
  $("badge").textContent = item?.status || "";
  $("message").textContent = item?.status === "Custom" ? "Your existing poster is protected." : "";
  const existing = item && item.status !== "Missing";
  $("placeholder").hidden = !!existing;
  $("placeholder").textContent = item ? "Generate a preview for this concert." : "No concert selected.";
  $("art").hidden = !existing;
  if (existing) $("art").src = "/api/current/" + encodeURIComponent(item.label) + "?v=" + Date.now();
  const list = $("library");
  list.replaceChildren();
  for (const concert of visible()) {
    const button = document.createElement("button");
    button.textContent = concert.label;
    button.setAttribute("aria-current", String(concert === selected));
    const status = document.createElement("small");
    status.textContent = concert.status + " poster";
    button.append(status);
    button.onclick = () => select(concert);
    list.append(button);
  }
  if (!list.children.length) list.textContent = concerts.length ? "No missing posters." : "No concerts found.";
  controls();
}
async function refresh() {
  concerts = await api("/api/library");
  select(visible().find((c) => c.label === selected?.label) || visible()[0]);
}
function template() {
  return { size: Number($("size").value), mode: $("mode").value, accent: $("accent").value, grain: $("grain").checked };
}
try {
  const saved = JSON.parse(localStorage.getItem("poster-template"));
  if (saved) {
    $("size").value = saved.size;
    $("mode").value = saved.mode;
    $("accent").value = saved.accent;
    $("grain").checked = saved.grain;
  }
} catch {}
function showFields() {
  $("seek").hidden = $("source").value !== "frame";
  $("accent").hidden = $("mode").value !== "Custom";
  $("percent").value = $("position").value + "%";
}
$("settings").oninput = () => {
  showFields();
  token = null;
  controls();
  $("message").textContent = "Generate a preview to see these changes.";
  try {
    localStorage.setItem("poster-template", JSON.stringify(template()));
  } catch {}
};
$("settings").onsubmit = (e) => {
  e.preventDefault();
  run(async () => {
    token = null;
    $("message").textContent = "Rendering preview…";
    const options = template();
    const result = await api("/api/preview/" + encodeURIComponent(selected.label), {
      ...options,
      accent: options.mode === "Custom" ? options.accent : null,
      source: $("source").value,
      position: Number($("position").value),
    });
    token = result.token;
    $("art").src = "/api/draft/" + token;
    $("art").hidden = false;
    $("placeholder").hidden = true;
    $("message").textContent =
      "Preview from " +
      (result.source === "deezer" ? "artist photo." : "video frame.") +
      (selected.status === "Custom" ? " Your existing poster is protected." : " Ready to save.");
  });
};
$("save").onclick = () =>
  run(async () => {
    const label = selected.label;
    await api("/api/save/" + token, {});
    token = null;
    await refresh();
    $("message").textContent = "Saved poster for " + label + ".";
  });
$("refresh").onclick = () => run(refresh);
$("filter").onchange = () => select(visible()[0]);
showFields();
run(refresh);
