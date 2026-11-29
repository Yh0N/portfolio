"use client";

import { FaGithub, FaInstagram, FaWhatsapp } from "react-icons/fa";
import { GrFacebookOption } from "react-icons/gr";

const Home = () => {
  return (
    <section
      id="home"
      className="py-24 relative overflow-hidden bg-[#121214]"
    >
      {/* Luz ambiental sutil naranja del pato */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-96 h-96 bg-[#E04902]/10 rounded-full blur-3xl pointer-events-none" />

      <div className="flex justify-center items-center min-h-[85vh] relative z-10 px-4">
        <div className="bg-[#18181B] border border-[#27272A] p-10 rounded-[48px] shadow-2xl max-w-sm w-full text-center relative hover:border-[#E04902]/40 transition-colors duration-300">
          
          {/* Avatar con anillo de gradiente naranja */}
          <div
            className="w-64 h-64 flex justify-center items-center mx-auto rounded-full p-1 shadow-lg"
            style={{
              background: "linear-gradient(135deg, #E04902, #FF7A00, #18181B)",
            }}
          >
            <img
              src="/yo.jpeg"
              alt="Jhon Fredy Moran"
              className="w-full h-full rounded-full object-cover border-4 border-[#18181B]"
            />
          </div>

          <h1 className="text-4xl font-bold text-white mt-8 tracking-tight">
            Jhon Fredy Moran
          </h1>
          <p className="mt-2 text-sm uppercase tracking-widest text-[#E04902] font-semibold">
            Ingeniería de Software
          </p>
          <p className="mt-1 text-sm text-[#A1A1AA]">
            Desarrollador Full Stack & Diseñador Creativo
          </p>

          {/* Redes sociales */}
          <div className="flex justify-center gap-3 mt-8">
            <a
              href="https://www.instagram.com/jhoxn_mx/"
              target="_blank"
              rel="noopener noreferrer"
              className="bg-[#202024] border border-[#27272A] hover:border-[#E04902] text-[#A1A1AA] hover:text-[#E04902] w-13 h-13 p-3 rounded-2xl shadow-md flex justify-center items-center transition-all duration-200 hover:-translate-y-1"
            >
              <FaInstagram className="text-2xl" />
            </a>

            <a
              href="https://github.com/Yh0N"
              target="_blank"
              rel="noopener noreferrer"
              className="bg-[#202024] border border-[#27272A] hover:border-[#E04902] text-[#A1A1AA] hover:text-[#E04902] w-13 h-13 p-3 rounded-2xl shadow-md flex justify-center items-center transition-all duration-200 hover:-translate-y-1"
            >
              <FaGithub className="text-2xl" />
            </a>

            <a
              href="https://api.whatsapp.com/send?phone=573133857361&text=Hola,%20Jhon%20Fredy%20Moran..."
              target="_blank"
              rel="noopener noreferrer"
              className="bg-[#202024] border border-[#27272A] hover:border-[#E04902] text-[#A1A1AA] hover:text-[#E04902] w-13 h-13 p-3 rounded-2xl shadow-md flex justify-center items-center transition-all duration-200 hover:-translate-y-1"
            >
              <FaWhatsapp className="text-2xl" />
            </a>

            <a
              href="https://www.facebook.com/profile.php?id=100025983790514"
              target="_blank"
              rel="noopener noreferrer"
              className="bg-[#202024] border border-[#27272A] hover:border-[#E04902] text-[#A1A1AA] hover:text-[#E04902] w-13 h-13 p-3 rounded-2xl shadow-md flex justify-center items-center transition-all duration-200 hover:-translate-y-1"
            >
              <GrFacebookOption className="text-2xl" />
            </a>
          </div>
        </div>
      </div>
    </section>
  );
};

export default Home;
