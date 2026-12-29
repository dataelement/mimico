// Drafts keep File objects in memory only. The server owns the durable copy.
import { t } from "./i18n.js";

const limit = 1024 * 1024;
const formats = ["image/png", "image/jpeg", "image/webp"];
const invalid = t("请使用有效的静态 PNG、JPEG 或 WebP 图片。");
const tooLarge = t("最多添加 4 张图片，单张不超过 8 MB，总计不超过 12 MB。");
const unsupported = t("此智能体暂不支持图片。");
const unavailable = t("无法加载图片。");
const hint = t("图片会发送给当前模型，请勿上传含有密钥的截图。");

const errors = {
  image_invalid: invalid,
  image_limit: tooLarge,
  image_dimensions: t("图片不能超过 2400 万像素，长边不能超过 16384 像素。"),
  image_pending: t("待处理的图片最多 4 张，请等 Mimico 处理上一批后再试。"),
  image_unsupported: unsupported,
  image_model_required: t("请先连接支持图片的模型。"),
  image_missing_text: t("请为目标添加文字说明。"),
  image_conflict: t("这条消息已提交，请先检查对话记录。"),
};

export function imageError(code) {
  if (Object.hasOwn(errors, code)) return errors[code];
}

export function imageProblem(files) {
  if (files.some((f) => !formats.includes(f.type) || !f.size)) return invalid;
  if (
    files.length > 4 ||
    files.some((f) => f.size > 8 * limit) ||
    files.reduce((size, file) => size + file.size, 0) > 12 * limit
  ) return tooLarge;
}

// Read the same file once for its thumbnail, viewer and outgoing request.
const reads = new WeakMap();
function dataURL(file) {
  if (!reads.has(file)) {
    reads.set(file, new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reader.onabort = () => reject(Error(invalid));
      reader.readAsDataURL(file);
    }));
  }
  return reads.get(file);
}

export function submissionId() {
  // getRandomValues also works for a console served over a LAN without TLS.
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
}

export async function imagePayload(agent, kind, text, files, client_id) {
  return { agent, kind, text, images: await Promise.all(files.map(dataURL)), client_id };
}

const validID = (id) => typeof id === "string" && /^[a-f0-9]{32}$/.test(id);
async function imageSource(image, thumbnail = false) {
  if (image instanceof File) return dataURL(image);
  if (!validID(image)) throw Error(unavailable);
  const response = await fetch("/api/images/" + image + (thumbnail ? "?thumbnail=1" : ""), {
    headers: { "X-Mimico": "console" },
  });
  if (!response.ok) throw Error(unavailable);
  const blob = await response.blob();
  if (!formats.includes(blob.type)) throw Error(unavailable);
  return dataURL(blob);
}

function showImage(image, modal) {
  modal(t("查看图片"), '<div class="image-viewer"><div class="loading" role="status"></div></div>', true);
  const viewer = document.querySelector("dialog .image-viewer");
  imageSource(image).then((src) => {
    const full = new Image();
    full.className = "enlarged-image";
    full.alt = t("图片");
    full.onerror = () => { viewer.textContent = unavailable; };
    full.src = src;
    viewer.replaceChildren(full);
  }).catch(() => { viewer.textContent = unavailable; });
}

function loadPreview(img, image) {
  const missing = () => { img.alt = unavailable; };
  img.onerror = missing;
  imageSource(image, true).then((src) => { img.src = src; }, missing);
}

// A long chat may reference hundreds of images. Fetch only thumbnails near
// the viewport, never the original unless the user opens the viewer.
let previews;
export function watchPreviews(log) {
  previews?.disconnect();
  const pending = log?.querySelectorAll("img[data-image]");
  if (!pending?.length) return;
  previews ??= new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) {
      const id = target.dataset.image;
      if (!isIntersecting || !target.isConnected || !id) continue;
      previews.unobserve(target);
      delete target.dataset.image;
      loadPreview(target, id);
    }
  }, { rootMargin: "200px" });
  pending.forEach((img) => previews.observe(img));
}

function preview(image, index, modal) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "image-preview";
  button.title = t("查看图片");
  button.onclick = () => showImage(image, modal);
  const img = new Image();
  img.alt = t("图片 {0}", index + 1);
  if (image instanceof File) loadPreview(img, image);
  else img.dataset.image = image;
  button.append(img);
  return button;
}

export function appendImages(bubble, event, modal) {
  const images = event.files ?? (Array.isArray(event.images) && event.images.filter(validID));
  if (!images?.length) return;
  const gallery = document.createElement("div");
  gallery.className = "message-images";
  images.forEach((image, i) => gallery.append(preview(image, i, modal)));
  bubble.append(gallery);
}

export function attachmentButton(ic) {
  return `<button type="button" class="ghost attach-image" aria-label="${t("添加图片")}">${ic("clip", 19)}</button>
    <input type="file" hidden multiple accept="${formats.join(",")}" aria-label="${t("选择图片")}">`;
}

export function bindImages(form, draft, agent, goal, { toast, modal, ic }) {
  const input = form.querySelector('input[type="file"]');
  const button = form.querySelector(".attach-image");
  const field = form.querySelector("textarea");
  const tray = form.querySelector(".image-tray");
  const allowed = !agent?.sample &&
    (!agent?.runtime || ["native", "dsh"].includes(agent.runtime));
  button.title = allowed ? t("添加图片") + " · " + hint : unsupported;
  button.setAttribute("aria-description", allowed ? hint : unsupported);
  button.disabled = !allowed;
  input.disabled = !allowed;
  button.onclick = () => input.click();

  function render() {
    tray.replaceChildren();
    tray.hidden = !draft.files.length;
    field.required = goal || !draft.files.length;
    draft.files.forEach((file, i) => {
      const item = document.createElement("span");
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "remove-image";
      remove.innerHTML = ic("x", 14);
      remove.title = t("移除图片 {0}", i + 1);
      remove.setAttribute("aria-label", remove.title);
      remove.onclick = () => {
        if (field.readOnly) return;
        draft.files.splice(i, 1);
        draft.client_id = undefined;
        render();
        field.focus({ preventScroll: true });
      };
      item.append(preview(file, i, modal), remove);
      tray.append(item);
    });
  }

  function add(files) {
    if (!files.length || field.readOnly) return;
    if (!allowed) return toast(unsupported);
    const combined = [...draft.files, ...files];
    const problem = imageProblem(combined);
    if (problem) return toast(problem);
    draft.files = combined;
    draft.client_id = undefined;
    render();
    field.focus({ preventScroll: true });
  }

  input.onchange = () => {
    add(input.files);
    input.value = "";
  };
  form.onpaste = (e) => {
    if (!e.clipboardData?.files.length) return;
    e.preventDefault();
    add(e.clipboardData.files);
  };
  for (const area of [form, form.parentElement.querySelector('[role="log"]')]) {
    area.ondragover = (e) => {
      if (!e.dataTransfer.types.includes("Files")) return;
      e.preventDefault();
      form.classList.add("drag-images");
    };
    area.ondragleave = (e) => {
      if (!area.contains(e.relatedTarget)) form.classList.remove("drag-images");
    };
    area.ondrop = (e) => {
      form.classList.remove("drag-images");
      if (!e.dataTransfer.files.length) return;
      e.preventDefault();
      add(e.dataTransfer.files);
    };
  }
  render();
}
