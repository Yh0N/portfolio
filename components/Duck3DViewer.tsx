"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { useGLTF, ContactShadows, OrbitControls } from "@react-three/drei";
import * as THREE from "three";

const MODEL_URL = "/streetwear_duck_v4.glb";

const ANIM_OPTIONS = [
  { id: "LookAround", label: "Mirar" },
  { id: "Idle", label: "Idle" },
  { id: "Wave", label: "Saludar" },
  { id: "Walk", label: "Caminar" },
] as const;

type AnimName = (typeof ANIM_OPTIONS)[number]["id"];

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
  const look = useRef({ yaw: 0, pitch: 0 });
  const finishedRef = useRef(onFinished);
  finishedRef.current = onFinished;

  // Reproduce la animación seleccionada con un crossfade suave
  useEffect(() => {
    const next = actions[anim];
    if (!next) return;
    const prev = current.current;
    if (prev === next) next.stop();
    next.reset();
    next.enabled = true;
    next.setEffectiveTimeScale(1);
    next.setEffectiveWeight(1);
    if (anim === "Wave") {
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

  // Al terminar "Saludar" volvemos automáticamente a Idle
  useEffect(() => {
    const handleFinished = (event: { action: THREE.AnimationAction }) => {
      if (event.action === actions["Wave"]) finishedRef.current();
    };
    mixer.addEventListener("finished", handleFinished);
    return () => {
      mixer.removeEventListener("finished", handleFinished);
      mixer.stopAllAction();
    };
  }, [mixer, actions]);

  useFrame((state, delta) => {
    mixer.update(delta);

    // Seguimiento de la cabeza hacia el puntero (extra sobre la animación activa)
    if (headBone) {
      const targetYaw = THREE.MathUtils.clamp(state.mouse.x * 0.55, -0.5, 0.5);
      const targetPitch = THREE.MathUtils.clamp(-state.mouse.y * 0.25, -0.22, 0.22);
      look.current.yaw = THREE.MathUtils.lerp(look.current.yaw, targetYaw, 0.08);
      look.current.pitch = THREE.MathUtils.lerp(look.current.pitch, targetPitch, 0.08);
      const extra = new THREE.Quaternion().setFromEuler(
        new THREE.Euler(look.current.pitch, look.current.yaw, 0, "YXZ")
      );
      headBone.quaternion.multiply(extra);
    }
  });

  return <primitive object={scene} />;
}

export default function Duck3DViewer() {
  const [anim, setAnim] = useState<{ name: AnimName; seq: number }>({ name: "LookAround", seq: 0 });

  const play = (name: AnimName) => {
    setAnim((prev) => ({ name, seq: prev.seq + 1 }));
  };

  return (
    <div className="w-full h-[600px] relative rounded-3xl overflow-hidden bg-gradient-to-b from-[#18181B] to-[#121214] border border-[#27272A] shadow-2xl">
      {/* Badge */}
      <div className="absolute top-6 left-6 z-10 flex items-center gap-2 bg-[#121214]/80 backdrop-blur-md px-4 py-2 rounded-full border border-[#27272A]">
        <span className="w-2.5 h-2.5 rounded-full bg-[#E04902] animate-pulse"></span>
        <span className="text-xs font-mono uppercase tracking-wider text-white">
          Blender 4.5 · GLB animado en tiempo real
        </span>
      </div>

      <div className="absolute bottom-20 left-1/2 -translate-x-1/2 z-10 w-full text-center px-4 pointer-events-none">
        <p className="text-[11px] text-[#A1A1AA] font-mono">
          Mueve el mouse para interactuar con la cabeza del pato
        </p>
      </div>

      {/* Selector de animaciones */}
      <div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-10 flex items-center gap-1 bg-[#121214]/80 backdrop-blur-md p-1.5 rounded-full border border-[#27272A]">
        {ANIM_OPTIONS.map((opt) => {
          const active = anim.name === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => play(opt.id)}
              className={`px-4 py-1.5 rounded-full text-xs font-semibold tracking-wide transition-all cursor-pointer ${
                active
                  ? "bg-[#E04902] text-white shadow-lg shadow-[#E04902]/30"
                  : "text-[#A1A1AA] hover:text-white"
              }`}
            >
              {opt.label}
            </button>
          );
        })}
      </div>

      <Canvas
        flat
        dpr={[1, 2]}
        camera={{ position: [0.68, 1.55, 5.45], fov: 36 }}
        className="w-full h-full cursor-grab active:cursor-grabbing"
      >
        <ambientLight intensity={1.7} />
        <hemisphereLight args={["#ffe6d5", "#2a1408", 1.1]} />
        <directionalLight position={[3, 6, 4]} intensity={2.8} color="#ffffff" />
        <directionalLight position={[-4, 3, -3]} intensity={1.5} color="#E04902" />
        <pointLight position={[0, 2.5, 3]} intensity={8} color="#FF7A00" />

        <DuckModel
          anim={anim.name}
          seq={anim.seq}
          onFinished={() =>
            setAnim((prev) => (prev.name === "Wave" ? { name: "Idle", seq: prev.seq + 1 } : prev))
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
    </div>
  );
}

useGLTF.preload(MODEL_URL);
