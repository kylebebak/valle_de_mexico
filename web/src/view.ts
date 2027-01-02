/**
 * Panning and zooming. While the map moves, the SVG that's already painted is only shifted and scaled, which is cheap.
 * When it stops, or when its edge comes into view, the SVG is painted again, sharp, for the part that's visible.
 */
export interface Box { left: number; top: number; width: number; height: number }

interface View { x: number; y: number; scale: number } // screen px = mm * scale + x

const SETTLE_MS = 140;
const REPAINT_EVERY_MS = 250;
const MARGIN = 0.25; // painted beyond each side of the window, as a share of its size
const MAX_PX_PER_MM = 22;
const CLICK_SLOP_PX = 5;

export class MapView {
  view: View = { x: 0, y: 0, scale: 1 };
  paintCount = 0;
  private svg: SVGSVGElement | null = null;
  private painted: View = { x: 0, y: 0, scale: 1 };
  private paintedSize = { width: 0, height: 0 };
  private paintedAtMs = 0;
  private settleTimer = 0;
  private animation = 0;
  private pointers = new Map<number, { x: number; y: number }>();
  private travelPx = 0;
  private readonly stage: HTMLElement;
  private readonly sheet: { widthMm: number; heightMm: number };
  private readonly usableArea: () => Box;
  onMove: () => void = () => {};
  onSettle: () => void = () => {};
  onTap: (x: number, y: number, type: string) => void = () => {};

  /** usableArea is the part of the window that no control covers, in px. */
  constructor(stage: HTMLElement, sheet: { widthMm: number; heightMm: number }, usableArea: () => Box) {
    this.stage = stage;
    this.sheet = sheet;
    this.usableArea = usableArea;
    this.listen();
  }

  show(svg: SVGSVGElement): void {
    this.svg?.remove();
    this.svg = svg;
    svg.setAttribute("preserveAspectRatio", "none");
    this.stage.prepend(svg);
    this.paint();
  }

  get fitScale(): number {
    const area = this.usableArea();
    return Math.min(area.width / this.sheet.widthMm, area.height / this.sheet.heightMm);
  }

  get showsWholeSheet(): boolean {
    return this.view.scale <= this.fitScale * 1.05;
  }

  get dragging(): boolean {
    return this.pointers.size > 0 && this.travelPx > CLICK_SLOP_PX;
  }

  centerMm(): { x: number; y: number } {
    const { x, y, scale } = this.view;
    return { x: (innerWidth / 2 - x) / scale, y: (innerHeight / 2 - y) / scale };
  }

  centerOn(xMm: number, yMm: number, scale: number): void {
    this.moveTo({ x: innerWidth / 2 - xMm * scale, y: innerHeight / 2 - yMm * scale, scale });
  }

  /** Show a piece of the sheet, in mm, as large as it fits. */
  fit(box: Box, animate = true, paddingPx = 14): void {
    const area = this.usableArea();
    const scale = Math.min((area.width - 2 * paddingPx) / box.width, (area.height - 2 * paddingPx) / box.height);
    const to = {
      x: area.left + area.width / 2 - (box.left + box.width / 2) * scale,
      y: area.top + area.height / 2 - (box.top + box.height / 2) * scale,
      scale,
    };
    if (animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) this.animateTo(to);
    else this.moveTo(to);
  }

  fitSheet(animate = true): void {
    this.fit({ left: 0, top: 0, width: this.sheet.widthMm, height: this.sheet.heightMm }, animate, 0);
  }

  zoomBy(factor: number, x = innerWidth / 2, y = innerHeight / 2): void {
    const { view } = this;
    const scale = Math.min(MAX_PX_PER_MM, Math.max(this.fitScale * 0.8, view.scale * factor));
    const ratio = scale / view.scale;
    this.moveTo({ x: x - (x - view.x) * ratio, y: y - (y - view.y) * ratio, scale });
  }

  panBy(dx: number, dy: number): void {
    this.moveTo({ ...this.view, x: this.view.x + dx, y: this.view.y + dy });
  }

  private animateTo(to: View): void {
    cancelAnimationFrame(this.animation);
    const from = this.view;
    // Interpolate the center, in mm, and the zoom by ratio, so that it feels even
    const mid = (v: View) => [(innerWidth / 2 - v.x) / v.scale, (innerHeight / 2 - v.y) / v.scale];
    const [ax, ay] = mid(from);
    const [bx, by] = mid(to);
    const startMs = performance.now();
    const step = (nowMs: number) => {
      const t = Math.min(1, Math.max(0, (nowMs - startMs) / 380));
      const ease = t * t * (3 - 2 * t);
      const scale = from.scale * (to.scale / from.scale) ** ease;
      const x = innerWidth / 2 - (ax + (bx - ax) * ease) * scale;
      const y = innerHeight / 2 - (ay + (by - ay) * ease) * scale;
      this.moveTo(t < 1 ? { x, y, scale } : to, true);
      if (t < 1) this.animation = requestAnimationFrame(step);
    };
    this.animation = requestAnimationFrame(step);
  }

  private moveTo(view: View, animating = false): void {
    if (!animating) cancelAnimationFrame(this.animation);
    // The middle of the window always stays on the sheet, so the map can't get lost
    const clamp = (offset: number, sizeMm: number, middle: number) =>
      Math.min(middle, Math.max(middle - sizeMm * view.scale, offset));
    this.view = {
      x: clamp(view.x, this.sheet.widthMm, innerWidth / 2),
      y: clamp(view.y, this.sheet.heightMm, innerHeight / 2),
      scale: view.scale,
    };
    this.place();
    if (this.edgeShows() && performance.now() - this.paintedAtMs > REPAINT_EVERY_MS) this.paint();
    clearTimeout(this.settleTimer);
    this.settleTimer = window.setTimeout(() => {
      this.paint();
      this.onSettle();
    }, SETTLE_MS);
    this.onMove();
  }

  /** Move the painted SVG to where the current view needs it. */
  private place(): void {
    const { view, painted, svg } = this;
    if (!svg) return;
    const ratio = view.scale / painted.scale;
    svg.style.transform = `translate(${view.x - painted.x * ratio}px, ${view.y - painted.y * ratio}px) scale(${ratio})`;
  }

  private edgeShows(): boolean {
    const { view, painted } = this;
    const ratio = view.scale / painted.scale;
    const left = view.x - painted.x * ratio - innerWidth * MARGIN * ratio;
    const top = view.y - painted.y * ratio - innerHeight * MARGIN * ratio;
    const { width, height } = this.paintedSize;
    return left > 0 || top > 0 || left + width * ratio < innerWidth || top + height * ratio < innerHeight;
  }

  private paint(): void {
    const { svg, view } = this;
    const unchanged = (["x", "y", "scale"] as const).every((k) => this.painted[k] === view[k]);
    if (!svg || (unchanged && svg.dataset.painted === `${innerWidth}x${innerHeight}`)) return;
    const [marginX, marginY] = [innerWidth * MARGIN, innerHeight * MARGIN];
    const [width, height] = [innerWidth + 2 * marginX, innerHeight + 2 * marginY];
    svg.setAttribute(
      "viewBox",
      [(-marginX - view.x) / view.scale, (-marginY - view.y) / view.scale, width / view.scale, height / view.scale].join(" "),
    );
    Object.assign(svg.style, {
      left: `${-marginX}px`, top: `${-marginY}px`, width: `${width}px`, height: `${height}px`,
      transformOrigin: `${marginX}px ${marginY}px`,
    });
    svg.dataset.painted = `${innerWidth}x${innerHeight}`;
    this.painted = { ...view };
    this.paintedSize = { width, height };
    this.paintedAtMs = performance.now();
    this.paintCount++;
    this.place();
  }

  private listen(): void {
    const { stage, pointers } = this;
    stage.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const linePx = e.deltaMode === WheelEvent.DOM_DELTA_LINE ? 30 : e.deltaMode === WheelEvent.DOM_DELTA_PAGE ? 400 : 1;
        const delta = Math.max(-240, Math.min(240, e.deltaY * linePx));
        this.zoomBy(Math.exp(-delta * (e.ctrlKey ? 0.01 : 0.002)), e.clientX, e.clientY); // ctrlKey: a trackpad pinch
      },
      { passive: false },
    );
    stage.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      cancelAnimationFrame(this.animation);
      if (pointers.size === 0) this.travelPx = 0;
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      stage.setPointerCapture(e.pointerId);
    });
    stage.addEventListener("pointermove", (e) => {
      const last = pointers.get(e.pointerId);
      if (!last) return;
      const now = { x: e.clientX, y: e.clientY };
      this.travelPx += Math.hypot(now.x - last.x, now.y - last.y);
      if (pointers.size === 1) {
        if (this.dragging) {
          stage.classList.add("dragging");
          this.panBy(now.x - last.x, now.y - last.y);
        } else return; // keep the start, so the first pixels aren't lost
      } else {
        const other = [...pointers].find(([id]) => id !== e.pointerId)![1];
        const spread = Math.hypot(now.x - other.x, now.y - other.y) / Math.max(1, Math.hypot(last.x - other.x, last.y - other.y));
        this.panBy((now.x - last.x) / 2, (now.y - last.y) / 2);
        this.zoomBy(spread, (now.x + other.x) / 2, (now.y + other.y) / 2);
      }
      pointers.set(e.pointerId, now);
    });
    const release = (e: PointerEvent) => {
      if (!pointers.delete(e.pointerId)) return;
      stage.classList.remove("dragging");
      if (e.type === "pointerup" && pointers.size === 0 && this.travelPx <= CLICK_SLOP_PX) this.onTap(e.clientX, e.clientY, e.pointerType);
    };
    stage.addEventListener("pointerup", release);
    stage.addEventListener("pointercancel", release);
    stage.addEventListener("dblclick", (e) => this.zoomBy(2, e.clientX, e.clientY));
    stage.addEventListener("keydown", (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const step = 90;
      const action: Record<string, () => void> = {
        ArrowLeft: () => this.panBy(step, 0), ArrowRight: () => this.panBy(-step, 0),
        ArrowUp: () => this.panBy(0, step), ArrowDown: () => this.panBy(0, -step),
        "+": () => this.zoomBy(1.4), "=": () => this.zoomBy(1.4), "-": () => this.zoomBy(1 / 1.4), "0": () => this.fitSheet(),
      };
      if (!action[e.key]) return;
      e.preventDefault();
      action[e.key]();
    });
    // Keep the same place in the middle, or the whole sheet if that's what was there
    let size = { width: innerWidth, height: innerHeight, fitScale: this.fitScale };
    addEventListener("resize", () => {
      const { view } = this;
      const [dx, dy] = [(innerWidth - size.width) / 2, (innerHeight - size.height) / 2];
      const wasWhole = view.scale <= size.fitScale * 1.05;
      size = { width: innerWidth, height: innerHeight, fitScale: this.fitScale };
      if (wasWhole) this.fitSheet(false);
      else this.moveTo({ ...view, x: view.x + dx, y: view.y + dy });
    });
  }
}
