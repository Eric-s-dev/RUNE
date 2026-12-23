// The browser keeps the selection. Send one file at a time to the same desk.
document.addEventListener("submit", event => {
  const form = event.target;
  const input = form.querySelector("input[type=file][multiple]");
  if (!input || input.files.length < 2) return;
  event.preventDefault();
  const files = Array.from(input.files);
  const action = event.submitter?.getAttribute("formaction") || form.getAttribute("action");
  const base = new FormData(form);
  base.delete("upload");
  const main = document.querySelector("main");
  const log = document.createElement("ol");
  const panel = document.createElement("section");
  const title = document.createElement("h2");
  title.tabIndex = -1;
  main.replaceChildren(title, log, panel);
  function next(index) {
    panel.replaceChildren();
    if (index === files.length) {
      title.textContent = form.dataset.done;
      const link = document.createElement("a");
      link.href = "./intake?ui=" + document.documentElement.lang;
      link.textContent = form.dataset.back;
      panel.append(link);
      title.focus();
      return;
    }
    const file = files[index];
    title.textContent = (index + 1) + " / " + files.length + " · " + base.get("account") + " · " + file.name;
    title.focus();
    const item = document.createElement("li");
    item.textContent = file.name;
    log.append(item);
    const button = document.createElement("button");
    button.textContent = event.submitter?.textContent || form.dataset.back;
    const skip = document.createElement("button");
    skip.textContent = form.dataset.skip;
    skip.onclick = () => { item.append(" · " + skip.textContent); next(index + 1); };
    panel.append(button, skip);
    const data = new FormData();
    for (const [key,value] of base) data.append(key,value);
    data.set("upload", file);
    if (action === "./intake-writeback") {
      const output = document.createElement("input");
      output.value = base.get("output").replace(/\.xlsx$/i, "-" + (index+1) + ".xlsx");
      output.setAttribute("aria-label", form.querySelector("[name=output]").parentElement.textContent);
      panel.prepend(output);
      button.onclick = () => { data.set("output",output.value); post(action,data); };
    } else {
      button.onclick = () => post(action,data);
    }
    async function post(url,body) {
      panel.replaceChildren("…");
      try {
        const response = await fetch(url,{method:"POST",body,cache:"no-store",redirect:"error"});
        const doc = new DOMParser().parseFromString(await response.text(),"text/html");
        const result = doc.querySelector("main");
        if (!result) throw Error();
        if (response.ok && result.querySelector('form[action="./intake-apply"]')) {
          panel.replaceChildren(...result.childNodes);
          panel.querySelectorAll("form").forEach(f => {
            if (!["./intake-apply","./intake-cancel"].includes(f.getAttribute("action"))) {
              f.remove();
              return;
            }
            f.onsubmit = e => {
              e.preventDefault();
              post(f.getAttribute("action"),new URLSearchParams(new FormData(f)));
            };
          });
          panel.querySelectorAll("a").forEach(a => a.removeAttribute("href"));
          title.focus();
          return;
        }
        item.append(" · " + (response.ok ? "✓ " : "⚠ ") +
          (result.querySelector('[role=alert],.panel[data-added],.panel h2,h2,[role=status]')?.innerText ||
           form.dataset.failed));
        if (result.querySelector("pre")) item.append(" · " + result.querySelector("pre").textContent);
      } catch {
        item.append(" · ⚠ " + form.dataset.failed);
      }
      next(index + 1);
    }
  }
  next(0);
});

// A company upload keeps the native file chooser and never sends on drop.
document.querySelectorAll(".company-drop").forEach(zone => {
  const input = zone.querySelector("input[type=file]");
  zone.addEventListener("dragover", event => event.preventDefault());
  zone.addEventListener("drop", event => {
    event.preventDefault();
    const files = event.dataTransfer.files;
    if (files.length === 1) input.files = files;
  });
});
