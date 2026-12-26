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
    { id: "L1", crop: "q3", delay: 2000, land: [1076, 259, 302], port: [318, 150, 104] }, // cream
    { id: "L2", crop: "q2", delay: 2200, land: [877, 443, 314],  port: [200, 240, 128] }, // cocoa
    { id: "L4", crop: "q1", delay: 2400, land: [1220, 620, 320], port: [332, 322, 112] }, // coral
    { id: "L3", crop: "q0", delay: 2600, land: [768, 783, 375],  port: [218, 424, 172] }, // apricot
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

    // Chrome positioning
    const logo = $("ovraLogo");
    if (logo) {
      logo.style.left = `${(isPort ? 20 : 48) * X}px`;
      logo.style.top = `${(isPort ? 24 : 34) * Y}px`;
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
        nav.style.top = `${26 * Y}px`;
        nav.style.gap = `${Math.max(14, 20 * S)}px`;
        nav.style.fontSize = `${Math.max(12, 13 * S)}px`;
      } else {
        nav.style.right = "auto";
        nav.style.left = `${190 * X}px`;
        nav.style.top = `${36 * Y}px`;
        nav.style.gap = `${Math.max(18, 34 * S)}px`;
        nav.style.fontSize = `${Math.max(12, 14 * S)}px`;
      }
    }

    const social = $("ovraSocial");
    if (social) {
      social.style.right = `${48 * X}px`;
      social.style.top = `${35 * Y}px`;
      social.style.gap = `${Math.max(14, 18 * S)}px`;
      const iconSize = Math.max(16, 18 * S);
      social.querySelectorAll("svg").forEach((svg) => {
        svg.style.width = `${iconSize}px`;
        svg.style.height = `${iconSize}px`;
      });
    }

    // Giant strip-masked word positioning & sizing
    const wordEl = $("ovraWord");
    let fontSize = (isPort ? 72 : 220) * S;
    const wordLeft = (isPort ? 20 : 186) * X;
    const wordTop = (isPort ? 468 : 205) * Y;
    const sw = Math.max(6, 26 * S);

    let wordWidth = 0;
    if (wordEl) {
      wordEl.style.left = `${wordLeft}px`;
      wordEl.style.top = `${wordTop}px`;
      wordWidth = buildWord(fontSize, sw);

      const maxWidth = isPort ? vw - 40 * X : vw - wordLeft - 36 * X;
      if (wordWidth > maxWidth && wordWidth > 0) {
        fontSize = fontSize * (maxWidth / wordWidth);
        wordWidth = buildWord(fontSize, sw);
      }

      wordEl.style.transformOrigin = `0px ${fontSize * 1.05}px`;
      if (introDone) {
        wordEl.style.transform = "none";
      }
    }

    // Pendant lamps positioning
    const lampsWrap = $("ovraLamps");
    if (lampsWrap) {
      LAMPS.forEach((spec) => {
        const lampEl = lampsWrap.querySelector(`[data-lamp="${spec.id}"]`);
        if (!lampEl) return;
        const [centreX, bottomY, width] = isPort ? spec.port : spec.land;
        const crop = CROPS[spec.crop];
        const w = width * S;
        const k = w / crop.w;
        const h = crop.h * k;
        const left = centreX * X - w / 2;
        const top = bottomY * Y - h;

        lampEl.style.width = `${w}px`;
        lampEl.style.height = `${h}px`;
        lampEl.style.left = `${left}px`;
        lampEl.style.top = `${top}px`;
        lampEl.style.backgroundImage = `url("${LAMP_SHEET_URL}")`;
        lampEl.style.backgroundSize = `${NAT * k}px auto`;
        lampEl.style.backgroundPosition = `${-crop.x * k}px ${-crop.y * k}px`;
        lampEl.style.setProperty("--cord-cx", `${crop.cx * 100}%`);
        lampEl.style.setProperty("--cord-w", `${Math.max(1.5, crop.cw * w)}px`);
        lampEl.style.setProperty("--cord-color", crop.cordColor);
      });
    }

    // Login panel positioning
    const panel = $("ovraLoginPanel");
    if (panel) {
      const panelLeft = (isPort ? 20 : 190) * X;
      const panelWidth = isPort
        ? Math.min(vw - 40 * X, 350 * X)
        : Math.max(290, Math.min(360, 340 * S));
      let panelTop = (isPort ? 590 : 505) * Y;

      panel.style.left = `${panelLeft}px`;
      panel.style.width = `${panelWidth}px`;
      panel.style.top = `${panelTop}px`;

      const rect = panel.getBoundingClientRect();
      if (panelTop + rect.height > vh - 16) {
        panelTop = Math.max(16, vh - rect.height - 16);
        panel.style.top = `${panelTop}px`;
      }
    }

    metrics = { fontSize, wordLeft, wordWidth, S, X, Y, isPort };
    return metrics;
  }

  function showFinalState() {
    clearPending();
    wordState = "in";
    introDone = true;

    const wordEl = $("ovraWord");
    if (wordEl) {
      wordEl.classList.remove("intro-hide");
      wordEl.style.transform = "none";
    }
    strips.forEach(({ span }) => {
      span.style.transform = WORD_STATES.in;
    });

    ["ovraLogo", "ovraNav", "ovraSocial"].forEach((id) => {
      const el = $(id);
      if (el) {
        el.classList.remove("intro-hide");
        el.style.opacity = "1";
      }
    });

    LAMPS.forEach((spec) => {
      const lampEl = document.querySelector(`#ovraLamps [data-lamp="${spec.id}"]`);
      if (lampEl) {
        lampEl.classList.remove("intro-hide");
        lampEl.style.transform = "none";
      }
    });

    const panel = $("ovraLoginPanel");
    if (panel) {
      panel.classList.remove("intro-hide");
      panel.style.opacity = "1";
      panel.style.transform = "none";
    }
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
      return;
    }

    const wordEl = $("ovraWord");
    const panel = $("ovraLoginPanel");
    const chromeIds = ["ovraLogo", "ovraNav", "ovraSocial"];

    // Pre-position giant word small & centered horizontally on its final baseline
    const startDx = (window.innerWidth - m.wordWidth * 0.345) / 2 - m.wordLeft;
    const startTransform = `translateX(${startDx}px) scale(0.345)`;
    if (wordEl) {
      wordEl.style.transform = startTransform;
    }

    // t = 200ms: giant word appears small and strips arrive from below
    timers.push(
      setTimeout(() => {
        if (!isLoginVisible() || !wordEl) return;
        wordEl.classList.remove("intro-hide");
        animateWord("out-down", "in", 0);
      }, 200)
    );

    // t = 1600ms: giant word grows to final scale 1; chrome fades in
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

        chromeIds.forEach((id) => {
          const el = $(id);
          if (!el) return;
          el.classList.remove("intro-hide");
          if (typeof el.animate === "function") {
            const anim = trackAnim(
              el.animate([{ opacity: 0 }, { opacity: 1 }], {
                duration: 300,
                easing: "linear",
                fill: "forwards",
              })
            );
            anim.onfinish = () => {
              el.style.opacity = "1";
              try {
                anim.cancel();
              } catch {}
            };
          } else {
            el.style.opacity = "1";
          }
        });
      }, 1600)
    );

    // t = 2000, 2200, 2400, 2600ms: lamps drop in order L1, L2, L4, L3
    LAMPS.forEach((spec) => {
      timers.push(
        setTimeout(() => {
          if (!isLoginVisible()) return;
          const lampEl = document.querySelector(`#ovraLamps [data-lamp="${spec.id}"]`);
          if (!lampEl) return;
          const rect = lampEl.getBoundingClientRect();
          const dropY = -(rect.bottom + 40);
          lampEl.classList.remove("intro-hide");

          if (typeof lampEl.animate === "function") {
            const anim = trackAnim(
              lampEl.animate(
                [{ transform: `translateY(${dropY}px)` }, { transform: "translateY(0px)" }],
                { duration: 850, easing: "cubic-bezier(.33,1,.68,1)", fill: "forwards" }
              )
            );
            anim.onfinish = () => {
              lampEl.style.transform = "none";
              try {
                anim.cancel();
              } catch {}
            };
          } else {
            lampEl.style.transform = "none";
          }
        }, spec.delay)
      );
    });

    // t = 2200ms: login panel fades and rises into place
    timers.push(
      setTimeout(() => {
        if (!isLoginVisible() || !panel) return;
        const riseY = 10 * m.S;
        panel.classList.remove("intro-hide");

        if (typeof panel.animate === "function") {
          const anim = trackAnim(
            panel.animate(
              [
                { opacity: 0, transform: `translateY(${riseY}px)` },
                { opacity: 1, transform: "translateY(0px)" },
              ],
              { duration: 400, easing: "cubic-bezier(.2,.7,.3,1)", fill: "forwards" }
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
      }, 2200)
    );

    timers.push(
      setTimeout(() => {
        introDone = true;
      }, 3450)
    );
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
    }, 80);
  }

  function relayout() {
    if (!isLoginVisible()) return;
    showFinalState();
    layout();
  }

  window.TaskTrackerLoginIntro = {
    relayout,
    animateWord,
  };

  window.addEventListener("resize", handleResize);
  document.addEventListener("DOMContentLoaded", () => {
    bindChromeLinks();
    runIntro();
  });
})();
