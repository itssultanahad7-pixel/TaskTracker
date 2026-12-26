(() => {
  const LAMP_SHEET_URL =
    "https://images.higgs.ai/?default=1&output=webp&url=https%3A%2F%2Fd8j0ntlcm91z4.cloudfront.net%2Fuser_38xzZboKViGWJOttwIXH07lWA1P%2Fhf_20261215_192941_a8fc605c-0e19-4dd4-bd85-4425a57e3fe1.png&w=2048&q=85";
  const NAT = 2048;

  const CROPS = {
    q0: { x: 76,   y: 4,    w: 872, h: 849, cx: 0.501, cw: 0.0298, cordColor: "#C88F6F" }, // apricot
    q1: { x: 1100, y: 4,    w: 872, h: 849, cx: 0.501, cw: 0.0298, cordColor: "#D58767" }, // coral
    q2: { x: 76,   y: 1028, w: 872, h: 849, cx: 0.501, cw: 0.0298, cordColor: "#715849" }, // cocoa
    q3: { x: 1100, y: 1028, w: 872, h: 849, cx: 0.501, cw: 0.0298, cordColor: "#CCBCAA" }, // cream
  };

  const FRAMES = {
    land: { W: 1440, H: 810 },
    port: { W: 390, H: 844 },
  };

  const LAMPS = [
    { id: "L1", crop: "q3", delay: 1200, land: [1240, 220, 250], port: [328, 248, 86] },  // cream
    { id: "L2", crop: "q2", delay: 1550, land: [1060, 390, 260], port: [224, 302, 96] },  // cocoa
    { id: "L4", crop: "q1", delay: 1900, land: [1340, 540, 280], port: [336, 358, 94] },  // coral
    { id: "L3", crop: "q0", delay: 2250, land: [1000, 740, 320], port: [244, 412, 112] }, // apricot
  ];

  const BOKEH_SPECS = [
    { left: 66, top: 18, size: 110, dur: "11s", delay: "-1s",  dx: "18px",  dy: "-24px", alpha: 0.38 },
    { left: 82, top: 12, size: 74,  dur: "9.5s", delay: "-3s", dx: "-14px", dy: "20px",  alpha: 0.32 },
    { left: 90, top: 44, size: 132, dur: "13s", delay: "-2s",  dx: "-22px", dy: "-18px", alpha: 0.34 },
    { left: 72, top: 56, size: 88,  dur: "10.5s", delay: "-4s", dx: "16px", dy: "-22px", alpha: 0.36 },
    { left: 58, top: 74, size: 64,  dur: "12s", delay: "-5s",  dx: "20px",  dy: "-14px", alpha: 0.28 },
    { left: 84, top: 78, size: 96,  dur: "14s", delay: "-2.5s", dx: "-18px", dy: "-20px", alpha: 0.30 },
    { left: 62, top: 38, size: 46,  dur: "8.8s", delay: "-1.5s", dx: "12px", dy: "16px",  alpha: 0.26 },
    { left: 78, top: 30, size: 58,  dur: "10s", delay: "-6s",  dx: "-10px", dy: "-18px", alpha: 0.32 },
    { left: 93, top: 64, size: 52,  dur: "11.5s", delay: "-3.5s", dx: "-14px", dy: "12px", alpha: 0.25 },
  ];

  const WORD_TEXT = "tasktracker";
  const WORD_STATES = {
    in: "none",
    "out-up": "translateY(-105%)",
    "out-down": "translateY(105%)",
  };

  let strips = [];
  let wordState = "out-down";
  let metrics = null;
  let timers = [];
  let activeAnimations = [];
  let resizeTimer = null;
  let introDone = false;

  // Parallax state (lerped smoothly via requestAnimationFrame)
  let parallaxRaf = null;
  let targetMX = 0;
  let targetMY = 0;
  let currentMX = 0;
  let currentMY = 0;
  let mouseBound = false;

  const $ = (id) => document.getElementById(id);

  function clearPending() {
    timers.forEach((t) => clearTimeout(t));
    timers = [];
    activeAnimations.forEach((anim) => {
      try {
        anim.cancel();
      } catch {}
    });
    activeAnimations = [];
  }

  function trackAnim(anim) {
    if (anim) activeAnimations.push(anim);
    return anim;
  }

  function isLoginVisible() {
    const view = $("loginView");
    return Boolean(view && !view.classList.contains("hidden"));
  }

  function getReducedMotion() {
    return (
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function populateBokeh() {
    const layer = document.querySelector("#ovraAmbient .ovra-bokeh-layer");
    if (!layer || layer.children.length > 0) return;

    BOKEH_SPECS.forEach((spec) => {
      const dot = document.createElement("span");
      dot.className = "ovra-bokeh";
      dot.style.left = `${spec.left}%`;
      dot.style.top = `${spec.top}%`;
      dot.style.width = `${spec.size}px`;
      dot.style.height = `${spec.size}px`;
      dot.style.setProperty("--dur", spec.dur);
      dot.style.setProperty("--delay", spec.delay);
      dot.style.setProperty("--dx", spec.dx);
      dot.style.setProperty("--dy", spec.dy);
      dot.style.setProperty("--alpha", String(spec.alpha));
      layer.appendChild(dot);
    });
  }

  function resetParallaxTransforms() {
    currentMX = 0;
    currentMY = 0;
    targetMX = 0;
    targetMY = 0;
    ["ovraLamps", "ovraAmbient", "ovraWordParallax", "ovraLoginParallax"].forEach((id) => {
      const layer = $(id);
      if (layer) layer.style.transform = "none";
    });
  }

  function stopParallax() {
    if (parallaxRaf !== null) {
      cancelAnimationFrame(parallaxRaf);
      parallaxRaf = null;
    }
  }

  function applyParallaxFrame() {
    parallaxRaf = null;
    if (!isLoginVisible() || getReducedMotion()) return;

    const lerp = 0.06;
    currentMX += (targetMX - currentMX) * lerp;
    currentMY += (targetMY - currentMY) * lerp;

    const maxShiftX = 18;
    const maxShiftY = 12;

    const lampsLayer = $("ovraLamps");
    const ambientLayer = $("ovraAmbient");
    const wordLayer = $("ovraWordParallax");
    const loginLayer = $("ovraLoginParallax");

    if (lampsLayer) {
      lampsLayer.style.transform = `translate3d(${(currentMX * maxShiftX * 1.0).toFixed(2)}px, ${(currentMY * maxShiftY * 1.0).toFixed(2)}px, 0)`;
    }
    if (ambientLayer) {
      ambientLayer.style.transform = `translate3d(${(currentMX * maxShiftX * 0.7).toFixed(2)}px, ${(currentMY * maxShiftY * 0.7).toFixed(2)}px, 0)`;
    }
    if (wordLayer) {
      wordLayer.style.transform = `translate3d(${(currentMX * maxShiftX * 0.4).toFixed(2)}px, ${(currentMY * maxShiftY * 0.4).toFixed(2)}px, 0)`;
    }
    if (loginLayer) {
      loginLayer.style.transform = `translate3d(${(currentMX * maxShiftX * 0.15).toFixed(2)}px, ${(currentMY * maxShiftY * 0.15).toFixed(2)}px, 0)`;
    }

    parallaxRaf = requestAnimationFrame(applyParallaxFrame);
  }

  function startParallax() {
    if (getReducedMotion() || !isLoginVisible()) return;
    if (!mouseBound) {
      mouseBound = true;
      window.addEventListener("pointermove", (e) => {
        if (!isLoginVisible() || getReducedMotion()) return;
        const vw = Math.max(1, window.innerWidth);
        const vh = Math.max(1, window.innerHeight);
        targetMX = (e.clientX / vw - 0.5) * 2;
        targetMY = (e.clientY / vh - 0.5) * 2;
      });
      document.addEventListener("pointerleave", () => {
        targetMX = 0;
        targetMY = 0;
      });
    }
    if (parallaxRaf === null) {
      parallaxRaf = requestAnimationFrame(applyParallaxFrame);
    }
  }

  function syncTabIndicator() {
    const indicator = $("ovraTabIndicator");
    if (!indicator) return;
    const activeTab = document.querySelector("#ovraLoginPanel .ovra-role-tab.active");
    if (!activeTab) return;
    indicator.style.width = `${activeTab.offsetWidth}px`;
    indicator.style.transform = `translateX(${activeTab.offsetLeft}px)`;
  }

  function buildWord(fontSize, sw) {
    const wordEl = $("ovraWord");
    if (!wordEl) return 0;

    wordEl.style.fontSize = `${fontSize}px`;
    wordEl.innerHTML = "";

    const ghost = document.createElement("span");
    ghost.className = "ghost";
    ghost.textContent = WORD_TEXT;
    wordEl.appendChild(ghost);

    const wordWidth = ghost.getBoundingClientRect().width;
    const count = Math.ceil(wordWidth / sw) + 1;
    let s = WORD_TEXT.length * 7 + WORD_TEXT.charCodeAt(0);
    strips = [];

    const initialT = WORD_STATES[wordState] || "none";
    for (let i = 0; i < count; i += 1) {
      s = (s * 9301 + 49297) % 233280;
      const r = s / 233280;

      const strip = document.createElement("div");
      strip.className = "strip";
      strip.style.left = `${i * sw}px`;
      strip.style.width = `${sw + 0.6}px`;

      const span = document.createElement("span");
      span.textContent = WORD_TEXT;
      span.style.left = `${-i * sw}px`;
      span.style.transform = initialT;

      strip.appendChild(span);
      wordEl.appendChild(strip);
      strips.push({ span, r });
    }

    return wordWidth;
  }

  function animateWord(fromState, toState, baseDelay = 0) {
    wordState = toState;
    const fromT = WORD_STATES[fromState] || "none";
    const toT = WORD_STATES[toState] || "none";
    const easing =
      toState === "in"
        ? "cubic-bezier(.22,.8,.3,1)"
        : "cubic-bezier(.6,0,.8,.4)";
    const reduced = getReducedMotion();

    strips.forEach(({ span, r }) => {
      span.style.transform = toT;
      if (!reduced && typeof span.animate === "function") {
        trackAnim(
          span.animate([{ transform: fromT }, { transform: toT }], {
            duration: 330,
            delay: baseDelay + r * 260,
            easing,
            fill: "backwards",
          })
        );
      }
    });
  }

  function layout() {
    if (!isLoginVisible()) return null;

    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const isPort = vw / vh < 1.05 || vw < 820;
    document.documentElement.classList.toggle("port", isPort);

    const frame = isPort ? FRAMES.port : FRAMES.land;
    const X = vw / frame.W;
    const Y = vh / frame.H;
    const S = Math.min(X, Y);

    // 1. Position Pendant Lamps first so word/panel can enforce strict clearance
    const lampsWrap = $("ovraLamps");
    let minLampLeft = vw;
    let minUpperLampLeft = vw;
    let maxLampBottom = 0;

    if (lampsWrap) {
      LAMPS.forEach((spec) => {
        const dropEl = lampsWrap.querySelector(`.ovra-lamp-drop[data-lamp="${spec.id}"]`);
        if (!dropEl) return;
        const lampEl = dropEl.querySelector(".ovra-lamp");
        const [centreX, bottomY, width] = isPort ? spec.port : spec.land;
        const crop = CROPS[spec.crop];
        const w = width * S;
        const k = w / crop.w;
        const h = crop.h * k;
        const left = centreX * X - w / 2;
        const top = bottomY * Y - h;

        dropEl.style.width = `${w}px`;
        dropEl.style.height = `${h}px`;
        dropEl.style.left = `${left}px`;
        dropEl.style.top = `${top}px`;

        if (lampEl) {
          lampEl.style.backgroundImage = `url("${LAMP_SHEET_URL}")`;
          lampEl.style.backgroundSize = `${NAT * k}px auto`;
          lampEl.style.backgroundPosition = `${-crop.x * k}px ${-crop.y * k}px`;
          lampEl.style.setProperty("--cord-cx", `${crop.cx * 100}%`);
          lampEl.style.setProperty("--cord-w", `${Math.max(1.5, crop.cw * w)}px`);
          lampEl.style.setProperty("--cord-color", crop.cordColor);
        }

        minLampLeft = Math.min(minLampLeft, left);
        if (top < 410 * Y) {
          minUpperLampLeft = Math.min(minUpperLampLeft, left);
        }
        maxLampBottom = Math.max(maxLampBottom, top + h);
      });
    }

    // 2. Chrome positioning (kept cleanly left of right-side lamp cords on desktop)
    const logo = $("ovraLogo");
    if (logo) {
      logo.style.left = `${(isPort ? 20 : 48) * X}px`;
      logo.style.top = `${(isPort ? 20 : 32) * Y}px`;
      const svg = logo.querySelector("svg");
      if (svg) {
        const lw = Math.max(20, 24 * S);
        svg.style.width = `${lw}px`;
        svg.style.height = `${lw * (22 / 24)}px`;
      }
    }

    const nav = $("ovraNav");
    if (nav) {
      if (isPort) {
        nav.style.left = "auto";
        nav.style.right = `${20 * X}px`;
        nav.style.top = `${22 * Y}px`;
        nav.style.gap = `${Math.max(14, 20 * S)}px`;
        nav.style.fontSize = `${Math.max(12, 13 * S)}px`;
      } else {
        nav.style.right = "auto";
        nav.style.left = `${112 * X}px`;
        nav.style.top = `${34 * Y}px`;
        nav.style.gap = `${Math.max(18, 32 * S)}px`;
        nav.style.fontSize = `${Math.max(12, 14 * S)}px`;
      }
    }

    const social = $("ovraSocial");
    if (social) {
      social.style.right = `${48 * X}px`;
      social.style.top = `${33 * Y}px`;
      social.style.gap = `${Math.max(14, 18 * S)}px`;
      const iconSize = Math.max(16, 18 * S);
      social.querySelectorAll("svg").forEach((svg) => {
        svg.style.width = `${iconSize}px`;
        svg.style.height = `${iconSize}px`;
      });
    }

    // 3. Giant strip-masked word ("tasktracker") with strict lamp clearance
    const wordEl = $("ovraWord");
    const wordLeft = isPort ? vw * 0.06 : 48 * X;
    const sw = Math.max(6, 26 * S);
    let fontSize = (isPort ? 76 : 185) * S;
    let wordWidth = 0;
    let wordTop = 0;
    let wordHeight = 0;

    if (wordEl) {
      const maxWidth = isPort
        ? vw * 0.88
        : Math.max(220, Math.min(vw * 0.58, minUpperLampLeft - wordLeft - 28 * S));

      wordEl.style.left = `${wordLeft}px`;
      wordWidth = buildWord(fontSize, sw);
      if (wordWidth > maxWidth && wordWidth > 0) {
        fontSize = fontSize * (maxWidth / wordWidth);
        wordWidth = buildWord(fontSize, sw);
      }

      const baselineY = isPort ? 148 * Y : 360 * Y;
      wordTop = isPort
        ? Math.max(60 * Y, baselineY - fontSize * 1.05)
        : baselineY - fontSize * 1.05;
      wordHeight = fontSize * 1.16;

      wordEl.style.top = `${wordTop}px`;
      wordEl.style.transformOrigin = `0px ${fontSize * 1.05}px`;
      if (introDone) {
        wordEl.style.transform = "none";
      }
    }

    // 4. Login panel positioning (strictly below word and clear of all lamps)
    const panel = $("ovraLoginPanel");
    if (panel) {
      let panelLeft;
      let panelWidth;
      let panelTop;

      if (isPort) {
        panelWidth = vw * 0.9;
        panelLeft = vw * 0.05;
        panelTop = Math.max(maxLampBottom + 18, 438 * Y);
      } else {
        panelLeft = 60 * X;
        panelWidth = Math.min(380 * S, Math.max(280, minLampLeft - panelLeft - 32 * S));
        panelTop = Math.max(440 * Y, wordTop + wordHeight + 20);
      }

      panel.style.left = `${panelLeft}px`;
      panel.style.width = `${panelWidth}px`;
      panel.style.top = `${panelTop}px`;

      const rect = panel.getBoundingClientRect();
      if (panelTop + rect.height > vh - 14) {
        const minAllowedTop = isPort ? maxLampBottom + 10 : wordTop + wordHeight + 12;
        panelTop = Math.max(minAllowedTop, vh - rect.height - 14);
        if (panelTop + rect.height > vh - 10) {
          panelTop = Math.max(12, vh - rect.height - 10);
        }
        panel.style.top = `${panelTop}px`;
      }
    }

    syncTabIndicator();
    metrics = { fontSize, wordLeft, wordTop, wordWidth, S, X, Y, isPort };
    return metrics;
  }

  function enableLampSway(specId = null) {
    if (getReducedMotion()) return;
    const selector = specId
      ? `#ovraLamps .ovra-lamp-drop[data-lamp="${specId}"] .ovra-lamp`
      : "#ovraLamps .ovra-lamp";
    document.querySelectorAll(selector).forEach((lampEl) => {
      lampEl.classList.add("sway-active");
    });
  }

  function showFinalState() {
    clearPending();
    wordState = "in";
    introDone = true;

    const ambient = $("ovraAmbient");
    if (ambient) {
      ambient.classList.remove("intro-hide");
      ambient.style.opacity = "1";
    }

    const wordEl = $("ovraWord");
    if (wordEl) {
      wordEl.classList.remove("intro-hide");
      wordEl.style.transform = "none";
    }
    strips.forEach(({ span }) => {
      span.style.transform = WORD_STATES.in;
    });

    ["ovraLogo", "ovraNav", "ovraSocial"].forEach((id) => {
      const node = $(id);
      if (node) {
        node.classList.remove("intro-hide");
        node.style.opacity = "1";
      }
    });

    LAMPS.forEach((spec) => {
      const dropEl = document.querySelector(`#ovraLamps .ovra-lamp-drop[data-lamp="${spec.id}"]`);
      if (dropEl) {
        dropEl.classList.remove("intro-hide");
        dropEl.style.transform = "none";
      }
    });
    if (!getReducedMotion()) {
      enableLampSway();
    }

    const panel = $("ovraLoginPanel");
    if (panel) {
      panel.classList.remove("intro-hide");
      panel.style.opacity = "1";
      panel.style.transform = "none";
    }

    syncTabIndicator();
  }

  function preloadLampSheet() {
    return new Promise((resolve) => {
      let settled = false;
      const done = () => {
        if (!settled) {
          settled = true;
          resolve();
        }
      };
      const img = new Image();
      img.onload = done;
      img.onerror = done;
      img.src = LAMP_SHEET_URL;
      setTimeout(done, 1500);
    });
  }

  async function runIntro() {
    populateBokeh();
    if (!isLoginVisible()) return;

    try {
      if (document.fonts && typeof document.fonts.load === "function") {
        await Promise.allSettled([
          document.fonts.load('800 100px "Inter Tight"'),
          document.fonts.load('400 16px Inter'),
          document.fonts.load('700 16px Inter'),
        ]);
      }
    } catch {}

    await preloadLampSheet();
    if (!isLoginVisible()) return;

    clearPending();
    wordState = "out-down";
    introDone = false;

    const m = layout();
    if (!m) return;

    if (getReducedMotion()) {
      showFinalState();
      resetParallaxTransforms();
      return;
    }

    const wordEl = $("ovraWord");
    const panel = $("ovraLoginPanel");
    const ambient = $("ovraAmbient");
    const chromeIds = ["ovraLogo", "ovraNav", "ovraSocial"];

    // Pre-position giant word small & centered horizontally on its final baseline
    const startDx = (window.innerWidth - m.wordWidth * 0.345) / 2 - m.wordLeft;
    const startTransform = `translateX(${startDx}px) scale(0.345)`;
    if (wordEl) {
      wordEl.style.transform = startTransform;
    }

    // 1. t = 200ms: "tasktracker" strips assemble from center small scale
    timers.push(
      setTimeout(() => {
        if (!isLoginVisible() || !wordEl) return;
        wordEl.classList.remove("intro-hide");
        animateWord("out-down", "in", 0);
      }, 200)
    );

    // 2. t = 1000ms: word expands smoothly to full size anchored on baseline; chrome & glow fade in
    timers.push(
      setTimeout(() => {
        if (!isLoginVisible()) return;
        if (wordEl && typeof wordEl.animate === "function") {
          const anim = trackAnim(
            wordEl.animate(
              [{ transform: startTransform }, { transform: "translateX(0px) scale(1)" }],
              { duration: 1600, easing: "cubic-bezier(.65,0,.35,1)", fill: "forwards" }
            )
          );
          anim.onfinish = () => {
            wordEl.style.transform = "none";
            try {
              anim.cancel();
            } catch {}
          };
        } else if (wordEl) {
          wordEl.style.transform = "none";
        }

        [...chromeIds, "ovraAmbient"].forEach((id) => {
          const node = $(id);
          if (!node) return;
          node.classList.remove("intro-hide");
          if (typeof node.animate === "function") {
            const anim = trackAnim(
              node.animate([{ opacity: 0 }, { opacity: 1 }], {
                duration: id === "ovraAmbient" ? 600 : 350,
                easing: "linear",
                fill: "forwards",
              })
            );
            anim.onfinish = () => {
              node.style.opacity = "1";
              try {
                anim.cancel();
              } catch {}
            };
          } else {
            node.style.opacity = "1";
          }
        });
      }, 1000)
    );

    // 3. t = 1200–2250ms: 4 lamps drop smoothly one after another, then begin pendulum sway
    LAMPS.forEach((spec) => {
      timers.push(
        setTimeout(() => {
          if (!isLoginVisible()) return;
          const dropEl = document.querySelector(`#ovraLamps .ovra-lamp-drop[data-lamp="${spec.id}"]`);
          if (!dropEl) return;
          const rect = dropEl.getBoundingClientRect();
          const dropY = -(rect.bottom + 40);
          dropEl.classList.remove("intro-hide");

          if (typeof dropEl.animate === "function") {
            const anim = trackAnim(
              dropEl.animate(
                [{ transform: `translateY(${dropY}px)` }, { transform: "translateY(0px)" }],
                { duration: 850, easing: "cubic-bezier(.33,1,.68,1)", fill: "forwards" }
              )
            );
            anim.onfinish = () => {
              dropEl.style.transform = "none";
              enableLampSway(spec.id);
              try {
                anim.cancel();
              } catch {}
            };
          } else {
            dropEl.style.transform = "none";
            enableLampSway(spec.id);
          }
        }, spec.delay)
      );
    });

    // 4. t = 2000ms: login panel fades and slides up smoothly
    timers.push(
      setTimeout(() => {
        if (!isLoginVisible() || !panel) return;
        const riseY = 14 * m.S;
        panel.classList.remove("intro-hide");
        syncTabIndicator();

        if (typeof panel.animate === "function") {
          const anim = trackAnim(
            panel.animate(
              [
                { opacity: 0, transform: `translateY(${riseY}px)` },
                { opacity: 1, transform: "translateY(0px)" },
              ],
              { duration: 450, easing: "cubic-bezier(.2,.7,.3,1)", fill: "forwards" }
            )
          );
          anim.onfinish = () => {
            panel.style.opacity = "1";
            panel.style.transform = "none";
            try {
              anim.cancel();
            } catch {}
          };
        } else {
          panel.style.opacity = "1";
          panel.style.transform = "none";
        }
      }, 2000)
    );

    timers.push(
      setTimeout(() => {
        introDone = true;
      }, 3150)
    );

    // Start continuous 3D camera mouse parallax loop
    startParallax();
  }

  function bindChromeLinks() {
    const logo = $("ovraLogo");
    if (logo) {
      logo.addEventListener("click", (e) => {
        e.preventDefault();
      });
    }

    const nav = $("ovraNav");
    if (nav) {
      nav.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", (e) => {
          e.preventDefault();
          const label = link.textContent.trim().toLowerCase();
          if (label === "roles") {
            $("tabEmployee")?.focus();
          } else if (label === "tasks") {
            const adminFields = $("adminFields");
            if (adminFields && !adminFields.classList.contains("hidden")) {
              $("adminPasswordInput")?.focus();
            } else {
              $("employeeCodeInput")?.focus();
            }
          }
        });
      });
    }

    const social = $("ovraSocial");
    if (social) {
      social.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", (e) => e.preventDefault());
      });
    }
  }

  function handleResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (!isLoginVisible()) return;
      showFinalState();
      layout();
      if (!getReducedMotion()) startParallax();
    }, 80);
  }

  function onShow() {
    if (!isLoginVisible()) return;
    populateBokeh();
    showFinalState();
    layout();
    if (getReducedMotion()) resetParallaxTransforms();
    else startParallax();
  }

  function onHide() {
    stopParallax();
    resetParallaxTransforms();
  }

  window.TaskTrackerLoginIntro = {
    relayout: onShow,
    onShow,
    onHide,
    syncTabIndicator,
    animateWord,
  };

  window.addEventListener("resize", handleResize);
  document.addEventListener("DOMContentLoaded", () => {
    bindChromeLinks();
    runIntro();
  });
})();
