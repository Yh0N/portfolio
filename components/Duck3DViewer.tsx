"use client";

import React, { useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { useGLTF, Environment, ContactShadows, OrbitControls } from "@react-three/drei";
import * as THREE from "three";

function DuckModel() {
  const gltf = useGLTF("/streetwear_duck.glb");
  const duckRef = useRef<THREE.Group>(null);
  const headRef = useRef<THREE.Object3D | null>(null);

  React.useEffect(() => {
    if (gltf.scene) {
      // Encontrar el objeto de la cabeza para rotarlo de forma independiente
      const head = gltf.scene.getObjectByName("Duck_Head_Rotator");
      if (head) {
        headRef.current = head;
      }
    }
  }, [gltf]);

  useFrame((state) => {
    // Coordenadas normalizadas del mouse (-1 a 1)
    const mouseX = state.mouse.x;
    const mouseY = state.mouse.y;

    if (headRef.current) {
      // Rotación suave de la cabeza hacia el puntero (interpolación LERP)
      headRef.current.rotation.y = THREE.MathUtils.lerp(
        headRef.current.rotation.y,
        mouseX * 0.9,
        0.08
      );
      headRef.current.rotation.x = THREE.MathUtils.lerp(
        headRef.current.rotation.x,
        -mouseY * 0.4,
        0.08
      );
    }

    if (duckRef.current) {
      // Leve balanceo orgánico del cuerpo completo
      duckRef.current.rotation.y = THREE.MathUtils.lerp(
        duckRef.current.rotation.y,
        mouseX * 0.25,
        0.05
      );
    }
  });

  return (
    <group ref={duckRef} position={[0, -1.3, 0]} scale={[1.15, 1.15, 1.15]}>
      <primitive object={gltf.scene} />
    </group>
  );
}

export default function Duck3DViewer() {
  return (
    <div className="w-full h-[600px] relative rounded-3xl overflow-hidden bg-gradient-to-b from-[#18181B] to-[#121214] border border-[#27272A] shadow-2xl">
      {/* Badge interactivo */}
      <div className="absolute top-6 left-6 z-10 flex items-center gap-2 bg-[#121214]/80 backdrop-blur-md px-4 py-2 rounded-full border border-[#27272A]">
        <span className="w-2.5 h-2.5 rounded-full bg-[#E04902] animate-pulse"></span>
        <span className="text-xs font-mono uppercase tracking-wider text-white">
          Render 3D en tiempo real (Blender 4.5 GLB)
        </span>
      </div>

      <div className="absolute bottom-6 left-6 z-10 text-xs text-[#A1A1AA] font-mono pointer-events-none">
        Mueve el mouse para interactuar con la cabeza del pato
      </div>

      <Canvas
        camera={{ position: [0, 0.4, 4.2], fov: 42 }}
        className="w-full h-full cursor-grab active:cursor-grabbing"
      >
        <ambientLight intensity={0.8} />
        <directionalLight position={[5, 8, 5]} intensity={1.8} color="#ffffff" castShadow />
        <directionalLight position={[-5, 4, -3]} intensity={0.6} color="#E04902" />
        <pointLight position={[0, 2, 2]} intensity={0.9} color="#FF7A00" />

        <DuckModel />

        <ContactShadows
          position={[0, -1.3, 0]}
          opacity={0.65}
          scale={5}
          blur={1.8}
          far={3}
          color="#000000"
        />
        
        <OrbitControls
          enableZoom={false}
          enablePan={false}
          maxPolarAngle={Math.PI / 2 + 0.1}
          minPolarAngle={Math.PI / 3}
        />
      </Canvas>
    </div>
  );
}

useGLTF.preload("/streetwear_duck.glb");
