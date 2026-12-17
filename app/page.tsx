"use client";

import dynamic from 'next/dynamic';
import About from '../components/About';
import Contact from '../components/Contact';
import Experience from '../components/Experience';
import Home from '../components/Home';
import Interests from '../components/Interests';
import MainframeHero from '../components/MainframeHero';
import Navbar from '../components/Navbar';
import Projects from '../components/Projects';

const Duck3DViewer = dynamic(() => import('../components/Duck3DViewer'), { ssr: false });

export default function Page() {
  return (
    <main>
      <Navbar />
      <Home />
      <About />
      <Projects />
      <Experience />
      <Interests />

      {/* Sección del personaje 3D animado en tiempo real */}
      <section className="py-20 px-6 max-w-5xl mx-auto">
        <header className="mb-10 text-center">
          <h2 className="text-4xl md:text-5xl font-extrabold text-white tracking-tight uppercase mb-3">
            PERSONAJE 3D <span className="text-[#E04902]">INTERACTIVO</span>
          </h2>
          <div className="h-1 w-20 bg-[#E04902] rounded-full mx-auto mb-4"></div>
          <p className="text-[#A1A1AA] text-base max-w-lg mx-auto">
            Pato streetwear riggeado y animado en Blender: 19 huesos, animaciones en tiempo real y una mirada que sigue suavemente al ratón.
          </p>
        </header>
        <Duck3DViewer />
      </section>

      <Contact />

      <section id="mainframe-hero" className="w-full">
        <MainframeHero />
      </section>
    </main>
  );
}
