import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { createDemoCounts } from "./demo-data.js";
import { advanceKeyPress, createPressQueue, mapKeyCounts, newKeyPresses, syncKeyTotal } from "./key-activity.js";
import { KEYBOARD_LAYOUT } from "./keyboard-layout.js";
import "./style.css";

const lowColor = new THREE.Color("#dce5dc");
const highColor = new THREE.Color("#176652");
const saturationCount = 50000;
const unit = 0.94;
const keyDepth = 0.87;
const keyHeight = 0.28;
const demoSequence = ["KeyE", "Space", "KeyA", "Enter", "ShiftLeft", "KeyR", "Backspace", "KeyU"];
const counts = new Map();
const entriesById = new Map();
const entriesByMesh = new Map();
const numberFormat = new Intl.NumberFormat("zh-CN");
let otherCount = null;
let summaryDirty = true;
let demoMode = false;
let demoSequenceIndex = 0;
let previousSnapshot = null;
let pollTimer;
let pollRequest;

const sceneElement = document.querySelector("#keyboard-scene");
const tooltip = document.querySelector("#key-tooltip");
const tooltipName = document.querySelector("#tooltip-name");
const tooltipCount = document.querySelector("#tooltip-count");
const totalCountElement = document.querySelector("#total-count");
const topKeyElement = document.querySelector("#top-key");
const otherCountElement = document.querySelector("#other-count");
const periodElement = document.querySelector("#period-range");
const countElement = document.querySelector("#key-count");
const sceneError = document.querySelector("#scene-error");
const resetViewButton = document.querySelector("#reset-view");
const simulateButton = document.querySelector("#simulate-press");
const modeButton = document.querySelector("#data-mode");
const dataStatus = document.querySelector("#data-status");
const dataLabel = document.querySelector("#data-status-label");
const sourceNotice = document.querySelector("#source-notice");
const sourceMessage = document.querySelector("#source-message");
const installLink = document.querySelector("#install-link");

const sourceStatus = {
  loading: ["连接中"],
  ready: ["XAssistant 数据"],
  pythonRecording: ["Python 正在统计"],
  pythonPaused: ["Python 统计已暂停"],
  pythonEmpty: ["Python 统计已暂停", "在 Python 记录端点击「开始统计」即可记录新数据。"],
  pythonError: ["读取失败", "Python 统计数据库暂时无法读取，网页正在重试。"],
  empty: ["暂无记录", "近三个月暂无记录。请在 XAssistant 的键盘页面确认已开始录制。"],
  demo: ["演示数据"],
  missing: ["未找到数据库", "请启动 XAssistant，在键盘页面点击「开始录制」。网页会自动重新读取。"],
  busy: ["数据库忙", "网页正在重试读取数据。"],
  error: ["读取失败", "请检查所选文件是否为 XAssistant 的键盘数据库。网页正在重试。"],
  offline: ["本地接口未连接", "请在 Python 记录端点击「打开 3D 网页」。"],
};

function formatCount(value) {
  return numberFormat.format(value);
}

function displayName(key) {
  if (key.id.endsWith("Left") && (key.label === "Shift" || key.label === "Ctrl")) return "左 " + key.label;
  if (key.id.endsWith("Right") && (key.label === "Shift" || key.label === "Ctrl")) return "右 " + key.label;
  return key.label + key.shiftLabel;
}

function colorIntensity(count) {
  const intensity = Math.log1p(count) / Math.log1p(saturationCount);
  return intensity <= 0.9 ? intensity : 1 - 0.1 * Math.exp((0.9 - intensity) / 0.1);
}

function createLabelTexture(label, shiftLabel, count, intensity) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = canvas.width;
  const context = canvas.getContext("2d");
  const textColor = intensity > 0.58 ? "#f4f7f4" : "#293531";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillStyle = textColor;
  const centerX = canvas.width / 2;
  context.font = "650 80px Segoe UI, sans-serif";
  context.fillText(label + shiftLabel, centerX, 76);
  context.globalAlpha = 0.84;
  context.font = "500 64px Segoe UI, sans-serif";
  context.fillText(formatCount(count), centerX, 188, canvas.width - 4);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

function updateKeyAppearance(entry, count) {
  const intensity = colorIntensity(count);
  entry.cap.material.color.copy(lowColor.clone().lerp(highColor, intensity));
  entry.labelMaterial.map.dispose();
  entry.labelMaterial.map = createLabelTexture(
    entry.definition.label,
    entry.definition.shiftLabel,
    count,
    intensity,
  );
  entry.labelMaterial.needsUpdate = true;
}

function setKeyCount(id, count) {
  if (counts.get(id) === count) return;
  counts.set(id, count);
  const entry = entriesById.get(id);
  if (entry) updateKeyAppearance(entry, count);
  summaryDirty = true;
}

function updateSummary() {
  if (!summaryDirty) return;
  summaryDirty = false;
  let total = otherCount ?? 0;
  let topCount = 0;
  let topKey;
  for (const key of KEYBOARD_LAYOUT) {
    const count = counts.get(key.id) ?? 0;
    total += count;
    if (count > topCount) {
      topKey = key;
      topCount = count;
    }
  }
  totalCountElement.textContent = otherCount === null ? "—" : formatCount(total);
  otherCountElement.textContent = otherCount === null ? "—" : formatCount(otherCount);
  topKeyElement.textContent = topKey ? displayName(topKey) + " · " + formatCount(topCount) : "—";
}

function resetPress(entry) {
  entry.press = createPressQueue();
  entry.cap.position.y = entry.baseY;
}

function applyCounts(nextCounts, nextOther, presses, reset) {
  if (otherCount !== nextOther) summaryDirty = true;
  otherCount = nextOther;
  for (const { id } of KEYBOARD_LAYOUT) {
    const total = nextCounts.get(id) ?? 0;
    const entry = entriesById.get(id);
    if (entry && reset) resetPress(entry);
    const displayed = entry ? syncKeyTotal(entry.press, total, presses?.get(id) ?? 0) : total;
    setKeyCount(id, displayed);
  }
  updateSummary();
}

function setDataStatus(state) {
  if (dataStatus.dataset.state === state) return;
  const [label, message = ""] = sourceStatus[state];
  dataStatus.dataset.state = state;
  dataLabel.textContent = label;
  sourceMessage.textContent = message;
  sourceNotice.hidden = !message;
  installLink.hidden = state !== "missing";
}

function stopPolling() {
  clearTimeout(pollTimer);
  pollRequest?.abort();
}

async function pollLiveCounts() {
  const request = new AbortController();
  pollRequest = request;
  let delay = 750;
  try {
    const query = previousSnapshot ? "?" + new URLSearchParams({ cursor: previousSnapshot.cursor }) : "";
    const response = await fetch("/api/keyboard" + query, { signal: request.signal, cache: "no-store" });
    if (!response.ok) throw new Error("Keyboard API returned " + response.status);
    const snapshot = await response.json();
    if (request.signal.aborted) return;

    periodElement.textContent = snapshot.period.start + " — " + snapshot.period.end;
    if (snapshot.status === "ready") {
      const { counts: nextCounts, other } = mapKeyCounts(snapshot.counts);
      const { counts: presses } = mapKeyCounts(newKeyPresses(snapshot, previousSnapshot));
      applyCounts(nextCounts, other, presses, snapshot.reset);
      const hasCounts = nextCounts.size > 0 || other > 0;
      if (snapshot.source === "python") {
        if (snapshot.recording) setDataStatus("pythonRecording");
        else setDataStatus(hasCounts ? "pythonPaused" : "pythonEmpty");
      } else {
        setDataStatus(hasCounts ? "ready" : "empty");
      }
      previousSnapshot = snapshot;
    } else {
      delay = 2000;
      setDataStatus(snapshot.source === "python" && snapshot.status === "error" ? "pythonError" : snapshot.status);
      if (snapshot.status === "missing") {
        previousSnapshot = null;
        applyCounts(new Map(), null, null, true);
      }
    }
  } catch {
    delay = 2000;
    if (!request.signal.aborted) setDataStatus("offline");
  } finally {
    if (!request.signal.aborted) {
      pollRequest = null;
      pollTimer = setTimeout(pollLiveCounts, delay);
    }
  }
}

function selectMode(demo) {
  stopPolling();
  demoMode = demo;
  previousSnapshot = null;
  periodElement.textContent = "最近三个月";
  modeButton.textContent = demo ? "真实统计" : "演示模式";
  simulateButton.hidden = !demo;
  if (demo) {
    demoSequenceIndex = 0;
    applyCounts(createDemoCounts(), 0, null, true);
    setDataStatus("demo");
  } else {
    applyCounts(new Map(), null, null, true);
    setDataStatus("loading");
    if (!document.hidden) void pollLiveCounts();
  }
}

function getKeyboardDimensions() {
  const left = Math.min(...KEYBOARD_LAYOUT.map((key) => (key.x - key.width / 2) * unit));
  const right = Math.max(...KEYBOARD_LAYOUT.map((key) => (key.x + key.width / 2) * unit));
  const front = Math.max(...KEYBOARD_LAYOUT.map((key) => key.z));
  const back = Math.min(...KEYBOARD_LAYOUT.map((key) => key.z));
  return { width: right - left, depth: front - back + keyDepth + 0.34 };
}

function createKeyboard(scene) {
  const dimensions = getKeyboardDimensions();
  const caseMesh = new THREE.Mesh(
    new RoundedBoxGeometry(dimensions.width + 0.52, 0.48, dimensions.depth + 0.54, 6, 0.18),
    new THREE.MeshStandardMaterial({ color: "#263532", roughness: 0.43, metalness: 0.18 }),
  );
  caseMesh.position.y = -0.07;
  caseMesh.castShadow = true;
  caseMesh.receiveShadow = true;
  scene.add(caseMesh);

  const plate = new THREE.Mesh(
    new RoundedBoxGeometry(dimensions.width + 0.16, 0.07, dimensions.depth + 0.16, 4, 0.1),
    new THREE.MeshStandardMaterial({ color: "#45534e", roughness: 0.58, metalness: 0.25 }),
  );
  plate.position.y = 0.17;
  plate.castShadow = true;
  plate.receiveShadow = true;
  scene.add(plate);

  const labelSize = keyDepth * 0.82;
  const labelGeometry = new THREE.PlaneGeometry(labelSize, labelSize);
  for (const definition of KEYBOARD_LAYOUT) {
    const keyWidth = definition.width * unit;
    const initialCount = counts.get(definition.id) ?? 0;
    const cap = new THREE.Mesh(
      new RoundedBoxGeometry(keyWidth * 0.94, keyHeight, keyDepth, 5, 0.075),
      new THREE.MeshStandardMaterial({
        color: lowColor.clone().lerp(highColor, colorIntensity(initialCount)),
        roughness: 0.38,
        metalness: 0.025,
      }),
    );
    cap.position.set(definition.x * unit, 0.37, definition.z);
    cap.castShadow = true;
    cap.receiveShadow = true;

    const labelMaterial = new THREE.MeshBasicMaterial({
      map: createLabelTexture(
        definition.label,
        definition.shiftLabel,
        initialCount,
        colorIntensity(initialCount),
      ),
      transparent: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
    });
    const label = new THREE.Mesh(labelGeometry, labelMaterial);
    label.rotation.x = -Math.PI / 2;
    label.position.y = keyHeight / 2 + 0.003;
    label.renderOrder = 2;
    cap.add(label);

    scene.add(cap);
    const entry = {
      definition,
      cap,
      labelMaterial,
      baseY: cap.position.y,
      press: createPressQueue(),
    };
    entriesById.set(definition.id, entry);
    entriesByMesh.set(cap, entry);
  }
}

function showTooltip(entry, event) {
  tooltipName.textContent = displayName(entry.definition);
  tooltipCount.textContent = otherCount === null ? "暂无数据" : formatCount(counts.get(entry.definition.id) ?? 0) + " 次";
  tooltip.style.left = Math.min(event.clientX + 14, window.innerWidth - 126) + "px";
  tooltip.style.top = Math.min(event.clientY + 14, window.innerHeight - 64) + "px";
  tooltip.hidden = false;
}

function renderFrame(time, renderer, camera, controls, scene, raycaster, pointer, hovered) {
  requestAnimationFrame((nextTime) => renderFrame(nextTime, renderer, camera, controls, scene, raycaster, pointer, hovered));
  controls.update();

  for (const entry of entriesById.values()) {
    const queue = entry.press;
    if (queue.startedAt === null && queue.pending === 0) continue;
    const { started, depth } = advanceKeyPress(queue, time);
    entry.cap.position.y = entry.baseY - depth * 0.11;
    if (started) setKeyCount(entry.definition.id, counts.get(entry.definition.id) + 1);
  }
  updateSummary();

  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObjects([...entriesByMesh.keys()], false)[0];
  const current = hit ? entriesByMesh.get(hit.object) : null;
  if (current !== hovered.entry) {
    hovered.entry = current;
    renderer.domElement.style.cursor = current ? "help" : "grab";
    if (current && hovered.pointerEvent) showTooltip(current, hovered.pointerEvent);
    else tooltip.hidden = true;
  } else if (current && hovered.pointerEvent) {
    showTooltip(current, hovered.pointerEvent);
  }

  renderer.render(scene, camera);
}

function setupScene() {
  try {
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#e9ede8");
    const width = sceneElement.clientWidth;
    const height = sceneElement.clientHeight;
    const camera = new THREE.PerspectiveCamera(34, width / height, 0.1, 100);
    const cameraDirection = new THREE.Vector3(0, 18, 11.5).normalize();

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    sceneElement.appendChild(renderer.domElement);

    scene.add(new THREE.HemisphereLight("#f7fbf7", "#718078", 2.1));
    const keyLight = new THREE.DirectionalLight("#fff8e8", 3.1);
    keyLight.position.set(-8, 13, 8);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(2048, 2048);
    keyLight.shadow.camera.left = -13;
    keyLight.shadow.camera.right = 13;
    keyLight.shadow.camera.top = 11;
    keyLight.shadow.camera.bottom = -11;
    scene.add(keyLight);
    const fill = new THREE.DirectionalLight("#b5d4c8", 0.75);
    fill.position.set(10, 7, -8);
    scene.add(fill);
    createKeyboard(scene);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 0.12, 0);
    controls.enableDamping = true;
    controls.dampingFactor = 0.065;
    controls.minDistance = 11;
    controls.maxDistance = 90;
    controls.maxPolarAngle = Math.PI * 0.43;
    let cameraInteracted = false;
    controls.addEventListener("start", () => {
      cameraInteracted = true;
    });
    controls.update();

    function fitCamera() {
      const dimensions = getKeyboardDimensions();
      const halfFovTangent = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2);
      const elevation = Math.atan2(18, 11.5);
      const horizontalSpan = dimensions.width + 0.52;
      const verticalSpan =
        (dimensions.depth + 0.54) * Math.cos(elevation) + 0.82 * Math.sin(elevation);
      const horizontalDistance = horizontalSpan / (2 * halfFovTangent * camera.aspect);
      const verticalDistance = verticalSpan / (2 * halfFovTangent);
      const distance = Math.max(horizontalDistance, verticalDistance) * 1.22;
      camera.position.copy(controls.target).addScaledVector(cameraDirection, distance);
      camera.lookAt(controls.target);
      controls.update();
    }

    fitCamera();

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2(2, 2);
    const hovered = { entry: null, pointerEvent: null };
    renderer.domElement.addEventListener("pointermove", (event) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
      hovered.pointerEvent = event;
    });
    renderer.domElement.addEventListener("pointerleave", () => {
      pointer.set(2, 2);
      hovered.pointerEvent = null;
      hovered.entry = null;
      tooltip.hidden = true;
    });

    const resizeObserver = new ResizeObserver(() => {
      const nextWidth = sceneElement.clientWidth;
      const nextHeight = sceneElement.clientHeight;
      camera.aspect = nextWidth / nextHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(nextWidth, nextHeight);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
      if (!cameraInteracted) fitCamera();
    });
    resizeObserver.observe(sceneElement);

    resetViewButton.addEventListener("click", () => {
      controls.target.set(0, 0.12, 0);
      cameraInteracted = false;
      fitCamera();
    });
    renderFrame(performance.now(), renderer, camera, controls, scene, raycaster, pointer, hovered);
  } catch (error) {
    entriesById.clear();
    entriesByMesh.clear();
    resetViewButton.disabled = true;
    sceneError.hidden = false;
    sceneError.textContent = "当前浏览器无法启动 3D 视图";
    console.error(error);
  }
}

function initializePage() {
  countElement.textContent = String(KEYBOARD_LAYOUT.length);
  const previewFromFile = window.location.protocol === "file:";
  selectMode(new URLSearchParams(window.location.search).get("demo") === "1" || previewFromFile);
  modeButton.addEventListener("click", () => {
    const url = new URL(window.location.href);
    if (demoMode) url.searchParams.delete("demo");
    else url.searchParams.set("demo", "1");
    window.history.replaceState(null, "", url);
    selectMode(!demoMode);
  });
  simulateButton.addEventListener("click", () => {
    const id = demoSequence[demoSequenceIndex];
    demoSequenceIndex = (demoSequenceIndex + 1) % demoSequence.length;
    const entry = entriesById.get(id);
    if (entry) entry.press.pending += 1;
    else {
      setKeyCount(id, counts.get(id) + 1);
      updateSummary();
    }
    simulateButton.classList.remove("button-pulse");
    void simulateButton.offsetWidth;
    simulateButton.classList.add("button-pulse");
  });
  document.addEventListener("visibilitychange", () => {
    if (demoMode) return;
    stopPolling();
    for (const entry of entriesById.values()) resetPress(entry);
    previousSnapshot = null;
    if (!document.hidden) void pollLiveCounts();
  });
  setupScene();
}

initializePage();
