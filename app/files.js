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

// Keep a company file in the browser until the operator confirms the preview.
document.addEventListener("dragover", event => {
  if (event.target.closest?.(".company-drop")) event.preventDefault();
});
document.addEventListener("drop", event => {
  const zone = event.target.closest?.(".company-drop");
  if (!zone) return;
  event.preventDefault();
  const files = event.dataTransfer.files;
  if (files.length === 1) zone.querySelector("input[type=file]").files = files;
});
document.addEventListener("submit", async event => {
  const form = event.target;
  if (!form.matches("form[data-company-preview]")) return;
  const files = form.elements.upload.files;
  if (files.length !== 1) return;
  event.preventDefault();
  const button = form.querySelector("button");
  if (button.disabled) return;
  button.disabled = true;
  try {
    const response = await fetch(form.action, {method:"POST",body:new FormData(form),
      cache:"no-store",redirect:"error",mode:"same-origin"});
    const page = new DOMParser().parseFromString(await response.text(),"text/html");
    const panel = page.querySelector("main");
    if (!panel) throw Error();
    const next = document.importNode(panel, true);
    const confirm = response.ok && next.querySelector('form[action="./business-apply"]');
    if (confirm) {
      try {
        confirm.elements.upload.files = files;
        if (confirm.elements.upload.files.length === 1) {
          confirm.querySelector("[data-company-file-reselect]").hidden = true;
          confirm.querySelector("[data-company-file-ready]").hidden = false;
        }
      } catch {
        // A browser that cannot transfer the FileList can use its file chooser.
      }
    }
    document.querySelector("main").replaceWith(next);
    const heading = next.querySelector("[role=alert],h2");
    if (heading) {
      heading.tabIndex = -1;
      heading.focus();
    }
  } catch {
    // Submit the same read-only preview using the native form.
    button.disabled = false;
    form.submit();
  }
});
