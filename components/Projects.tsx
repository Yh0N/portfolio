'use client';

import React, { useState } from 'react';
import { FaGithub, FaChevronDown } from 'react-icons/fa';

const projectsData = [
  {
    id: 1,
    title: "Portfolio",
    description: "Portfolio interactivo personal con animación de vídeo guiada por movimiento de ratón, diseño de alta fidelidad con temática streetwear y optimizado con Next.js y Tailwind CSS.",
    image: "/fondo.png",
    link: "https://github.com/Yh0N/portfolio",
    tags: ["Next.js", "React", "Tailwind CSS", "Canvas LERP"]
  },
  {
    id: 2,
    title: "Exploro API",
    description: "API REST en Python con FastAPI para apoyar PYMES locales. Arquitectura por capas (routers, servicios, repositorios) para un código limpio y escalable. Explora lugares, negocios y puntos de interés por categorías.",
    image: "/exploro%20api.jpg",
    link: "https://github.com/Yh0N/Exploro-API",
    tags: ["Python", "FastAPI", "Arquitectura por Capas", "PYMES"]
  },
  {
    id: 3,
    title: "Airbnb Clone · Exploro",
    description: "Clone de Airbnb desarrollado con React y TypeScript que consume la Exploro API. Permite explorar lugares turísticos, negocios locales y PYMES organizados por categorías.",
    image: "/exploro%20airbnb.jpg",
    link: "https://github.com/Yh0N/airbnb-clone-exploro",
    tags: ["React", "TypeScript", "Exploro API", "Clone"]
  },
  {
    id: 4,
    title: "VersusMatch",
    description: "App móvil para comparar equipos de fútbol, retar a otros equipos y pactar lugares de encuentro para los partidos. Diseñada para que los equipos puedan organizarse fácilmente desde el celular.",
    image: "/vesus%20match.jpg",
    link: "https://github.com/Yh0N/VersusMatch",
    tags: ["Flutter", "Dart", "Mobile"]
  },
  {
    id: 5,
    title: "AgroClima",
    description: "App móvil para ayudar a campesinos con la predicción del clima y alertas de heladas. Incluye un bot de Telegram en Python que notifica en tiempo real sobre condiciones climáticas peligrosas para los cultivos.",
    image: "/agroclima.jpg",
    link: "https://github.com/Yh0N/agro-clima",
    tags: ["Flutter", "Dart", "Python", "Telegram Bot"]
  },
  {
    id: 6,
    title: "En desarrollo...",
    description: "Trabajando en nuevos proyectos de software, interfaces inmersivas y arquitecturas backend.",
    image: "/fondo.png",
    link: "https://github.com/Yh0N",
    tags: ["Coming Soon"]
  }
];

const Projects = () => {
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const toggleExpand = (id: number) => {
    if (window.innerWidth < 768) {
      setExpandedId(expandedId === id ? null : id);
    }
  };

  return (
    <section id="projects" className="py-24 bg-[#121214] px-6 sm:px-12 md:px-16 relative">
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-0 right-0 w-[500px] h-[500px] rounded-full bg-[#E04902]/5 blur-[140px]" />
        <div className="absolute bottom-0 left-0 w-[500px] h-[500px] rounded-full bg-[#E04902]/5 blur-[140px]" />
      </div>

      <div className="max-w-7xl mx-auto relative z-10">
        <header className="mb-16 text-center">
          <h2 className="text-4xl md:text-6xl font-extrabold text-white tracking-tight mb-4 uppercase">
            Mis <span className="text-[#E04902]">Proyectos</span>
          </h2>
          <div className="h-1 w-20 bg-[#E04902] rounded-full shadow-[0_0_12px_#E04902] mx-auto mb-6"></div>
          <p className="text-lg text-[#A1A1AA] max-w-2xl mx-auto">
            Explora algunos de mis trabajos. Pasa el cursor o toca un proyecto para descubrir los detalles.
          </p>
        </header>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {projectsData.map((project) => {
            const isExpanded = expandedId === project.id;

            return (
              <article
                key={project.id}
                onClick={() => toggleExpand(project.id)}
                className={`group relative bg-[#18181B] rounded-3xl shadow-xl border border-[#27272A] hover:border-[#E04902]/60 cursor-pointer transition-all duration-500 ease-in-out
                  md:h-[380px] md:overflow-hidden
                  ${isExpanded ? 'h-auto border-[#E04902]/40 shadow-[0_10px_30px_rgba(224,73,2,0.15)]' : 'h-[140px] overflow-hidden'}`
                }
              >
                {/* Background image */}
                <div className="absolute inset-0 rounded-3xl overflow-hidden">
                  <div
                    className={`absolute inset-0 bg-cover bg-center transition-transform duration-700 md:group-hover:scale-110 ${isExpanded ? 'scale-110' : ''}`}
                    style={{ backgroundImage: `url(${project.image})` }}
                  />
                </div>

                {/* ── DESKTOP layout ── */}
                <div className="hidden md:block absolute inset-0 bg-gradient-to-t from-[#18181B] via-[#18181B]/40 to-transparent" />

                {/* Título fijo en la parte inferior */}
                <div className="hidden md:block absolute bottom-6 left-6 right-6 z-10">
                  <h3 className="font-bold text-2xl text-white drop-shadow-[0_2px_4px_rgba(0,0,0,0.8)] group-hover:opacity-0 transition-opacity duration-300">
                    {project.title}
                  </h3>
                </div>

                {/* Overlay completo al hacer hover */}
                <div className="hidden md:flex absolute inset-0 bg-[#18181B]/95 backdrop-blur-md flex-col justify-end p-6 z-20 opacity-0 group-hover:opacity-100 translate-y-3 group-hover:translate-y-0 transition-all duration-400">
                  <h3 className="font-bold text-2xl text-[#E04902] mb-3">{project.title}</h3>
                  <p className="text-gray-200 text-sm mb-4 leading-relaxed">{project.description}</p>
                  <div className="flex gap-2 mb-5 flex-wrap">
                    {project.tags.map((tag, i) => (
                      <span key={i} className="text-xs font-mono bg-[#E04902]/10 text-[#FF5E14] px-3 py-1 rounded-full border border-[#E04902]/30">
                        {tag}
                      </span>
                    ))}
                  </div>
                  <a
                    href={project.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="bg-[#E04902] hover:bg-[#FF5E14] text-white font-semibold px-5 py-2.5 rounded-full shadow-lg shadow-[#E04902]/25 hover:shadow-[#E04902]/40 hover:-translate-y-0.5 transition-all flex items-center gap-2 w-fit text-sm"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <FaGithub className="text-lg" />
                    Ver Repositorio
                  </a>
                </div>

                {/* ── MOBILE layout ── */}
                <div className={`md:hidden relative z-10 p-5 flex flex-col h-full ${isExpanded ? '' : 'justify-end'}`}>
                  {!isExpanded && (
                    <div className="absolute inset-0 bg-gradient-to-t from-[#18181B] via-[#18181B]/50 to-transparent pointer-events-none" />
                  )}
                  {isExpanded && (
                    <div className="absolute inset-0 bg-[#18181B]/95 backdrop-blur-md pointer-events-none" />
                  )}

                  <div className="relative flex justify-between items-center w-full">
                    <h3 className={`font-bold text-white drop-shadow-[0_2px_4px_rgba(0,0,0,0.8)] ${isExpanded ? 'text-2xl text-[#E04902] mb-3' : 'text-xl'}`}>
                      {project.title}
                    </h3>
                    <div className={`bg-[#202024] p-2 rounded-full border border-[#27272A] transition-transform duration-300 ${isExpanded ? 'rotate-180 border-[#E04902]' : ''}`}>
                      <FaChevronDown className="text-[#E04902] text-sm" />
                    </div>
                  </div>

                  {isExpanded && (
                    <div className="relative mt-3 flex flex-col">
                      <p className="text-gray-200 text-sm mb-4 leading-relaxed">{project.description}</p>
                      <div className="flex gap-2 mb-4 flex-wrap">
                        {project.tags.map((tag, i) => (
                          <span key={i} className="text-xs font-mono bg-[#E04902]/10 text-[#FF5E14] px-3 py-1 rounded-full border border-[#E04902]/30">
                            {tag}
                          </span>
                        ))}
                      </div>
                      <a
                        href={project.link}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="bg-[#E04902] hover:bg-[#FF5E14] text-white font-semibold px-5 py-2.5 rounded-full shadow-lg transition-all flex items-center gap-2 w-fit text-sm"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <FaGithub className="text-lg" />
                        Ver Repositorio
                      </a>
                    </div>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
};

export default Projects;
