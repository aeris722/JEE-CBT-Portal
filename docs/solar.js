// Projection of a gravity well and inclined, elliptical orbits.
export function animateSystem(canvas) {
  const ctx = canvas.getContext("2d");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  const tau = 2 * Math.PI;
  const planets = [
    [65, 4, "#c7b8b1", 3.2],
    [97, 7, "#ffd899", 4.6],
    [134, 10, "#4ac2ff", 0.6],
    [172, 6, "#fb8666", 2.3],
    [222, 23, "#eead79", 3.5],
    [278, 17, "#ffda91", 0.31],
    [324, 10, "#89ebdf", 1.93],
    [380, 9, "#7298ff", 5.7],
  ];
  function sphere(x, y, r, color, sun = false) {
    const shade = ctx.createRadialGradient(
      x - r * 0.4,
      y - r * 0.5,
      r * 0.04,
      x,
      y,
      r,
    );
    shade.addColorStop(0, "#fff8e3");
    shade.addColorStop(0.38, color);
    shade.addColorStop(0.92, sun ? "#ff9b45" : "#141634");
    shade.addColorStop(1, color);
    ctx.beginPath();
    ctx.arc(x, y, r, 0, tau);
    ctx.fillStyle = shade;
    ctx.fill();
  }
  function draw(time) {
    if (!canvas.isConnected) return;
    const t = still.matches ? 0 : time / 1000;
    const ratio = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.round(canvas.clientWidth * ratio),
      h = Math.round(canvas.clientHeight * ratio);
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    ctx.clearRect(0, 0, w, h);
    let scale = Math.min(w / 820, h / 480);
    ctx.setTransform(scale, 0, 0, scale, w / 2, h * 0.48);
    ctx.rotate(-0.128);
    for (let line = -20; line <= 20; line++) {
      for (const axis of [0, 1]) {
        ctx.beginPath();
        for (let i = -56; i <= 56; i++) {
          const u = axis ? line * 27 : i * 10,
            v = axis ? i * 10 : line * 27;
          const d = Math.hypot(u, v);
          const well =
            117 / Math.sqrt(1 + (d * d) / 3900) +
            3 * Math.cos(d * 0.042 - t * 1.4);
          ctx.lineTo(u + v * 0.29, 42 + v * 0.345 + well);
        }
        ctx.strokeStyle =
          "rgba(113,149,238," + (0.29 - 0.012 * Math.abs(line)) + ")";
        ctx.lineWidth = 0.9;
        ctx.stroke();
      }
    }
    const objects = [];
    planets.forEach(([a, r, color, phase], i) => {
      const e = 0.04 + 0.025 * (i % 3),
        b = a * Math.sqrt(1 - e * e) * 0.365;
      const m = phase + t * 1.12 * Math.pow(65 / a, 1.5);
      let E = m;
      for (let k = 0; k < 4; k++) E = m + e * Math.sin(E);
      const x = a * (Math.cos(E) - e),
        y = b * Math.sin(E);
      ctx.beginPath();
      ctx.ellipse(-a * e, 0, a, b, 0, 0, tau);
      ctx.strokeStyle = i === 2 ? "#91e5fcb8" : "#b1ccff68";
      ctx.lineWidth = i === 2 ? 1.6 : 1;
      ctx.stroke();
      objects.push([x, y, r, color, i]);
    });
    const glow = ctx.createRadialGradient(0, 0, 17, 0, 0, 125);
    glow.addColorStop(0, "#ffd170dd");
    glow.addColorStop(0.26, "#f58d4f55");
    glow.addColorStop(1, "#ff704000");
    ctx.fillStyle = glow;
    ctx.fillRect(-125, -125, 250, 250);
    objects.push([0, 0, 35, "#ffed86", -1]);
    for (const [x, y, r, color, i] of objects.sort((a, b) => a[1] - b[1])) {
      const ring = (start) => {
        ctx.beginPath();
        ctx.ellipse(x, y, r * 1.85, r * 0.5, -0.28, start, start + Math.PI);
        ctx.strokeStyle = "#f4ce95";
        ctx.lineWidth = 3;
        ctx.stroke();
      };
      if (i === 5) ring(Math.PI);
      sphere(x, y, r, color, i === -1);
      if (i === 5) ring(0);
    }
    ctx.rotate(0.128);
    ctx.font = "italic 21px Georgia, serif";
    ctx.fillStyle = "#e6e5ffcf";
    ctx.fillText("F = Gm₁m₂ / r²", -340, -144);
    ctx.fillText("T² = 4π²a³ / GM", 154, 178);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (!still.matches) frame = requestAnimationFrame(draw);
  }
  let frame;
  const resize = new ResizeObserver(() => {
    cancelAnimationFrame(frame);
    draw(performance.now());
  });
  resize.observe(canvas);
  const change = () => {
    cancelAnimationFrame(frame);
    draw(performance.now());
  };
  still.addEventListener("change", change);
  return () => {
    cancelAnimationFrame(frame);
    resize.disconnect();
    still.removeEventListener("change", change);
  };
}
