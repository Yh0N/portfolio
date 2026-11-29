'use client';

import { FaLaptopCode, FaPlane } from "react-icons/fa";
import { GiFullMotorcycleHelmet } from "react-icons/gi";
import { IoLogoGameControllerB } from "react-icons/io";
import { IoCarSportSharp } from "react-icons/io5";

const About = () => {
  return (
    <section id="about" className="py-24 bg-[#121214] relative overflow-hidden">
      {/* Background Ambient Glows naranja */}
      <div className="absolute top-20 left-10 w-[400px] h-[400px] rounded-full bg-[#E04902]/5 blur-[140px] pointer-events-none" />
      <div className="absolute bottom-10 right-10 w-[400px] h-[400px] rounded-full bg-[#E04902]/5 blur-[140px] pointer-events-none" />

      <div className="max-w-7xl mx-auto px-6 relative z-10">
        <div className="bg-[#18181B] p-8 md:p-14 rounded-[40px] shadow-2xl border border-[#27272A] hover:border-[#E04902]/30 transition-colors duration-500">
          
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            
            {/* Image Section */}
            <div className="lg:col-span-5 order-1 lg:order-2 relative group flex justify-center items-center">
              <div className="absolute inset-0 bg-[#E04902]/15 rounded-[30px] blur-xl group-hover:bg-[#E04902]/25 transition-all duration-500"></div>
              
              <div className="relative w-full max-w-[450px] lg:max-w-full aspect-[4/3] rounded-[30px] overflow-hidden border border-[#27272A] group-hover:border-[#E04902]/60 transition-colors duration-500 shadow-2xl transform group-hover:-translate-y-1">
                <img
                  src="/AboutMe.jpeg"
                  alt="Jhon Fredy Moran"
                  className="w-full h-full object-cover object-left transition-transform duration-700 group-hover:scale-105"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-[#18181B] via-transparent to-transparent opacity-50"></div>
              </div>
            </div>

            {/* Text & Interests Section */}
            <div className="lg:col-span-7 order-2 lg:order-1 flex flex-col justify-center">
              <header className="mb-8 text-center lg:text-left">
                <h2 className="text-4xl sm:text-5xl md:text-6xl font-extrabold text-white tracking-tight mb-4 uppercase">
                  Sobre <span className="text-[#E04902]">Mí</span>
                </h2>
                <div className="h-1 w-20 bg-[#E04902] rounded-full shadow-[0_0_12px_#E04902] mx-auto lg:mx-0"></div>
              </header>

              <div className="space-y-6 text-[#A1A1AA] text-lg md:text-xl leading-relaxed text-center lg:text-left">
                <p>
                  Soy estudiante de Ingeniería de Software en la Universidad Cooperativa de Colombia. Vivo en Pasto, y
                  una de mis mayores pasiones son las <strong className="text-white font-medium">motos</strong>. Me encantaría tener una moto de alto cilindraje en el
                  futuro. Durante mi formación, me he dedicado a aprender sobre tecnología y desarrollo,
                  siempre buscando mejorar.
                </p>

                <p>
                  Además, me encanta jugar videojuegos. Uno de mis favoritos es <span className="text-white font-medium italic">Red Dead Redemption</span>, y siempre disfruto
                  de perderme en sus historias. Estoy muy ansioso por unirme a un equipo de desarrollo para colaborar y crear productos innovadores.
                </p>
              </div>

              {/* Redesigned Interests Mini-Grid */}
              <div className="mt-12">
                <h3 className="text-xl font-bold uppercase tracking-wider text-white mb-6 text-center lg:text-left">
                  Mis Intereses
                </h3>
                
                <div className="flex flex-wrap justify-center lg:justify-start gap-3">
                  <div className="flex items-center gap-3 bg-[#202024] border border-[#27272A] hover:border-[#E04902] hover:shadow-[0_0_20px_rgba(224,73,2,0.15)] px-5 py-3 rounded-2xl transition-all duration-300 hover:-translate-y-1 group cursor-pointer">
                    <FaPlane className="text-[#E04902] text-xl group-hover:scale-110 transition-transform" />
                    <span className="text-gray-200 font-medium">Viajar</span>
                  </div>

                  <div className="flex items-center gap-3 bg-[#202024] border border-[#27272A] hover:border-[#E04902] hover:shadow-[0_0_20px_rgba(224,73,2,0.15)] px-5 py-3 rounded-2xl transition-all duration-300 hover:-translate-y-1 group cursor-pointer">
                    <GiFullMotorcycleHelmet className="text-[#E04902] text-xl group-hover:scale-110 transition-transform" />
                    <span className="text-gray-200 font-medium">Motos</span>
                  </div>

                  <div className="flex items-center gap-3 bg-[#202024] border border-[#27272A] hover:border-[#E04902] hover:shadow-[0_0_20px_rgba(224,73,2,0.15)] px-5 py-3 rounded-2xl transition-all duration-300 hover:-translate-y-1 group cursor-pointer">
                    <IoCarSportSharp className="text-[#E04902] text-xl group-hover:scale-110 transition-transform" />
                    <span className="text-gray-200 font-medium">Carros</span>
                  </div>

                  <div className="flex items-center gap-3 bg-[#202024] border border-[#27272A] hover:border-[#E04902] hover:shadow-[0_0_20px_rgba(224,73,2,0.15)] px-5 py-3 rounded-2xl transition-all duration-300 hover:-translate-y-1 group cursor-pointer">
                    <IoLogoGameControllerB className="text-[#E04902] text-xl group-hover:scale-110 transition-transform" />
                    <span className="text-gray-200 font-medium">Videojuegos</span>
                  </div>

                  <div className="flex items-center gap-3 bg-[#202024] border border-[#27272A] hover:border-[#E04902] hover:shadow-[0_0_20px_rgba(224,73,2,0.15)] px-5 py-3 rounded-2xl transition-all duration-300 hover:-translate-y-1 group cursor-pointer">
                    <FaLaptopCode className="text-[#E04902] text-xl group-hover:scale-110 transition-transform" />
                    <span className="text-gray-200 font-medium">Programación</span>
                  </div>
                </div>
              </div>

            </div>

          </div>
        </div>
      </div>
    </section>
  );
};

export default About;
