"use client";

import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useGLTF, ContactShadows, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

const MODEL_URL = "/3d/duck_rigged.glb";
// El modelo original mide ~1.09 m; se escala para igualar el encuadre del visor.
const MODEL_SCALE = 2.1;

const ANIM_OPTIONS = [
  { id: "Idle", label: "Reposo (mira al ratón)", short: "Idle" },
  { id: "LookAround", label: "Mirar alrededor", short: "Mirar" },
  { id: "LeftNod", label: "Mirar a la izquierda y asentir", short: "Asentir" },
  { id: "CallMe", label: "Llamar (shaka al oído)", short: "Llamar" },
] as const;

type AnimName = (typeof ANIM_OPTIONS)[number]["id"];

// Gestos de una sola vez: se reproducen completos y vuelven solos a Idle
const ONE_SHOT: ReadonlySet<AnimName> = new Set<AnimName>(["LeftNod", "CallMe"]);

interface DuckModelProps {
  anim: AnimName;
  seq: number;
  onFinished: () => void;
}

function DuckModel({ anim, seq, onFinished }: DuckModelProps) {
  const gltf = useGLTF(MODEL_URL);
  const scene = useMemo(() => gltf.scene, [gltf]);
  const mixer = useMemo(() => new THREE.AnimationMixer(scene), [scene]);
  const actions = useMemo(() => {
    const map: Record<string, THREE.AnimationAction> = {};
    gltf.animations.forEach((clip) => {
      map[clip.name] = mixer.clipAction(clip);
    });
    return map;
  }, [gltf, mixer]);

  const current = useRef<THREE.AnimationAction | null>(null);
  const headBone = useMemo(() => scene.getObjectByName("head"), [scene]);
  const neckBone = useMemo(() => scene.getObjectByName("neck"), [scene]);
  const look = useRef({ yaw: 0, pitch: 0, weight: 1 });
  const tmp = useMemo(() => ({ euler: new THREE.Euler(), quat: new THREE.Quaternion() }), []);
  const finishedRef = useRef(onFinished);
  finishedRef.current = onFinished;
  const gl = useThree((state) => state.gl);
  const rootScene = useThree((state) => state.scene);

  // Doble cara como en Blender (si no, Three.js descarta las caras traseras de los dedos finos
  // del guante y parecen recortes de papel) + normales suaves.
  useEffect(() => {
    scene.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.frustumCulled = false;
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      mats.forEach((m) => {
        if (m) {
          m.side = THREE.DoubleSide;
          m.needsUpdate = true;
        }
      });
    });
  }, [scene]);

  // Entorno de estudio PBR generado localmente (sin descargas) para un sombreado como el de Blender
  useEffect(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const room = new RoomEnvironment();
    const envRT = pmrem.fromScene(room, 0.04);
    rootScene.environment = envRT.texture;
    (rootScene as THREE.Scene & { environmentIntensity?: number }).environmentIntensity = 0.9;
    return () => {
      rootScene.environment = null;
      envRT.dispose();
      pmrem.dispose();
    };
  }, [gl, rootScene]);

  // Reproduce la animación seleccionada con un crossfade suave.
  // LeftNod y CallMe son gestos de una sola vez.
  useEffect(() => {
    const next = actions[anim];
    if (!next) return;
    const prev = current.current;
    if (prev === next) next.stop();
    next.reset();
    next.enabled = true;
    next.setEffectiveTimeScale(1);
    next.setEffectiveWeight(1);
    if (ONE_SHOT.has(anim)) {
      next.setLoop(THREE.LoopOnce, 1);
      next.clampWhenFinished = true;
    } else {
      next.setLoop(THREE.LoopRepeat, Infinity);
      next.clampWhenFinished = false;
    }
    next.fadeIn(0.25).play();
    if (prev && prev !== next) prev.fadeOut(0.25);
    current.current = next;
  }, [anim, seq, actions]);

  // Al terminar un gesto volvemos automáticamente a Idle (con crossfade)
  useEffect(() => {
    const handleFinished = (event: { action: THREE.AnimationAction }) => {
      if (event.action === actions["LeftNod"] || event.action === actions["CallMe"]) finishedRef.current();
    };
    mixer.addEventListener("finished", handleFinished);
    return () => {
      mixer.removeEventListener("finished", handleFinished);
      mixer.stopAllAction();
    };
  }, [mixer, actions]);

  useFrame((state, delta) => {
    mixer.update(delta);

    // Mirada al ratón: giro suave (damped) repartido entre cuello (38 %) y cabeza (62 %),
    // aplicado encima de la animación activa para que nunca haya saltos.
    const dt = Math.min(delta, 0.05);
    const damp = 1 - Math.exp(-7.5 * dt);
    const targetYaw = THREE.MathUtils.clamp(state.mouse.x * 0.62, -0.62, 0.62);
    const targetPitch = THREE.MathUtils.clamp(-state.mouse.y * 0.30, -0.26, 0.26);
    look.current.yaw += (targetYaw - look.current.yaw) * damp;
    look.current.pitch += (targetPitch - look.current.pitch) * damp;

    // Durante los gestos (LeftNod, CallMe) la mirada al ratón se desvanece para verlos limpios
    const weightTarget = ONE_SHOT.has(anim) ? 0 : 1;
    look.current.weight += (weightTarget - look.current.weight) * damp;
    const w = look.current.weight;

    const t = state.clock.elapsedTime;
    const yaw = (look.current.yaw + Math.sin(t * 0.45) * 0.018) * w;
    const pitch = (look.current.pitch + Math.sin(t * 0.8) * 0.010) * w;

    if (neckBone && w > 0.001) {
      tmp.euler.set(pitch * 0.35, yaw * 0.38, yaw * 0.08, "YXZ");
      neckBone.quaternion.multiply(tmp.quat.setFromEuler(tmp.euler));
    }
    if (headBone && w > 0.001) {
      tmp.euler.set(pitch * 0.65, yaw * 0.62, 0, "YXZ");
      headBone.quaternion.multiply(tmp.quat.setFromEuler(tmp.euler));
    }
  });

  return (
    <group scale={MODEL_SCALE}>
      <primitive object={scene} />
    </group>
  );
}

function DotsIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
      <circle cx="8" cy="3" r="1.5" />
      <circle cx="8" cy="8" r="1.5" />
      <circle cx="8" cy="13" r="1.5" />
    </svg>
  );
}

export default function Duck3DViewer() {
  const [anim, setAnim] = useState<{ name: AnimName; seq: number }>({ name: "Idle", seq: 0 });
  const [menuOpen, setMenuOpen] = useState(false);
  const menuId = useId();
  const wrapRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const focusFirstOnOpen = useRef(false);

  const activeOption = ANIM_OPTIONS.find((opt) => opt.id === anim.name) ?? ANIM_OPTIONS[0];

  const closeMenu = useCallback((restoreFocus = false) => {
    setMenuOpen(false);
    if (restoreFocus) triggerRef.current?.focus({ preventScroll: true });
  }, []);

  const choose = (name: AnimName) => {
    setAnim((prev) => ({ name, seq: prev.seq + 1 }));
    setMenuOpen(false);
    triggerRef.current?.focus({ preventScroll: true });
  };

  // Cierre al hacer clic fuera y foco inicial cuando el menú se abre con teclado
  useEffect(() => {
    if (!menuOpen) return;
    if (focusFirstOnOpen.current) {
      focusFirstOnOpen.current = false;
      itemRefs.current[0]?.focus({ preventScroll: true });
    }
    const onPointerDown = (event: PointerEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(event.target as Node)) setMenuOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [menuOpen]);

  const onTriggerKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      focusFirstOnOpen.current = true;
      setMenuOpen(true);
    } else if (event.key === "Escape" && menuOpen) {
      event.preventDefault();
      closeMenu(true);
    } else if (event.key === "Tab") {
      setMenuOpen(false);
    }
  };

  const onMenuKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const count = ANIM_OPTIONS.length;
    const current = itemRefs.current.findIndex((el) => el === document.activeElement);
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const dir = event.key === "ArrowDown" ? 1 : -1;
      const base = current < 0 ? (dir === 1 ? -1 : 0) : current;
      itemRefs.current[(base + dir + count) % count]?.focus({ preventScroll: true });
    } else if (event.key === "Home") {
      event.preventDefault();
      itemRefs.current[0]?.focus({ preventScroll: true });
    } else if (event.key === "End") {
      event.preventDefault();
      itemRefs.current[count - 1]?.focus({ preventScroll: true });
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeMenu(true);
    } else if (event.key === "Tab") {
      setMenuOpen(false);
    }
  };

  return (
    <div className="w-full h-[600px] relative rounded-3xl overflow-hidden bg-[#111113] border border-white/[0.06] shadow-2xl">
      {/* Badge */}
      <div className="pointer-events-none absolute top-6 left-6 z-10 flex items-center gap-2 rounded-full border border-white/10 bg-[#121214]/80 px-4 py-2 backdrop-blur-md">
        <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-[#E04902]" />
        <span className="font-mono text-xs uppercase tracking-wider text-white">
          Blender 4.5 · GLB animado en tiempo real
        </span>
      </div>

      {/* Menú de animaciones: un solo botón de tres puntos */}
      <div ref={wrapRef} className="absolute top-5 right-5 z-20">
        <button
          ref={triggerRef}
          type="button"
          aria-haspopup="menu"
          aria-expanded={menuOpen}
          aria-controls={menuId}
          aria-label={`Opciones de animación (actual: ${activeOption.short})`}
          title="Animaciones"
          onClick={() => setMenuOpen((open) => !open)}
          onKeyDown={onTriggerKeyDown}
          className={`flex h-10 w-10 items-center justify-center rounded-full border border-white/10 backdrop-blur-md transition-colors duration-200 hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E04902] cursor-pointer ${
            menuOpen ? "bg-white/10 text-white" : "bg-white/[0.04] text-white/65"
          }`}
        >
          <span className={`transition-transform duration-200 motion-reduce:transition-none ${menuOpen ? "rotate-90" : ""}`}>
            <DotsIcon />
          </span>
        </button>

        <div
          id={menuId}
          role="menu"
          aria-label="Animación"
          aria-hidden={!menuOpen}
          onKeyDown={onMenuKeyDown}
          className={`absolute right-0 top-12 w-64 origin-top-right rounded-2xl border border-white/10 bg-[#17171a]/95 p-1.5 shadow-[0_24px_60px_-12px_rgba(0,0,0,0.85)] backdrop-blur-xl transition-all duration-150 ease-out motion-reduce:transition-none ${
            menuOpen
              ? "visible translate-y-0 scale-100 opacity-100"
              : "invisible pointer-events-none -translate-y-1 scale-[0.97] opacity-0"
          }`}
        >
          <p className="px-3 pt-2 pb-1.5 text-[10px] font-mono uppercase tracking-[0.18em] text-white/35">
            Animación
          </p>
          {ANIM_OPTIONS.map((opt, index) => {
            const active = anim.name === opt.id;
            return (
              <button
                key={opt.id}
                ref={(el) => {
                  itemRefs.current[index] = el;
                }}
                type="button"
                role="menuitemradio"
                aria-checked={active}
                tabIndex={menuOpen ? 0 : -1}
                onClick={() => choose(opt.id)}
                className={`flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2 text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E04902] cursor-pointer ${
                  active
                    ? "bg-white/[0.07] text-white"
                    : "text-[#A1A1AA] hover:bg-white/[0.05] hover:text-white focus:bg-white/[0.05] focus:text-white"
                }`}
              >
                <span>{opt.label}</span>
                <span
                  aria-hidden="true"
                  className={`h-1.5 w-1.5 shrink-0 rounded-full transition-colors duration-150 ${
                    active ? "bg-[#E04902]" : "bg-transparent"
                  }`}
                />
              </button>
            );
          })}
        </div>
      </div>

      <Canvas
        flat
        dpr={[1, 2]}
        camera={{ position: [0.68, 1.55, 5.45], fov: 36 }}
        className="w-full h-full cursor-grab active:cursor-grabbing"
      >
        <ambientLight intensity={0.75} />
        <hemisphereLight args={["#ffe6d5", "#2a1408", 0.55]} />
        <directionalLight position={[3, 6, 4]} intensity={2.1} color="#ffffff" />
        <directionalLight position={[-4, 3, -3]} intensity={1.0} color="#E04902" />
        <pointLight position={[0, 2.5, 3]} intensity={4} color="#FF7A00" />

        <DuckModel
          anim={anim.name}
          seq={anim.seq}
          onFinished={() =>
            setAnim((prev) => (ONE_SHOT.has(prev.name) ? { name: "Idle", seq: prev.seq + 1 } : prev))
          }
        />

        <ContactShadows
          position={[0, 0.001, 0]}
          opacity={0.6}
          scale={4.6}
          blur={2}
          far={2.5}
          color="#000000"
        />

        <OrbitControls
          makeDefault
          enableZoom={false}
          enablePan={false}
          maxPolarAngle={Math.PI / 2 + 0.08}
          minPolarAngle={Math.PI / 3.1}
          target={[0, 1.08, 0]}
        />
      </Canvas>

      {/* Hint */}
      <div className="pointer-events-none absolute bottom-6 left-1/2 z-10 w-full -translate-x-1/2 px-4 text-center">
        <p className="font-mono text-[11px] text-[#A1A1AA]">
          Mueve el mouse: el pato te mira · arrastra para girar la cámara
        </p>
      </div>
    </div>
  );
}

useGLTF.preload(MODEL_URL);
