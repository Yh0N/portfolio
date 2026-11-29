'use client';

import emailjs from 'emailjs-com';
import React, { useState, useEffect } from 'react';
import { FaGithub, FaPhoneAlt, FaWhatsapp, FaFacebookF } from 'react-icons/fa';
import { FaXTwitter } from 'react-icons/fa6';
import { FiInstagram } from 'react-icons/fi';
import { IoLocationSharp } from 'react-icons/io5';
import { SiGmail } from 'react-icons/si';

const Contact = () => {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [isSent, setIsSent] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const emailData = { name, email, subject, message };

    try {
      const response = await emailjs.send(
        'service_qddqsx5',
        'template_6xjhq9g',
        emailData,
        'dhe_zqToo0R3Tas0a'
      );
      console.log('Correo enviado:', response.status, response.text);
      setIsSent(true);
      setError('');
      setName('');
      setEmail('');
      setSubject('');
      setMessage('');
    } catch (err) {
      console.error('Error al enviar el correo:', err);
      setError('Hubo un error al enviar el mensaje. Intenta nuevamente.');
    }
  };

  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      const icons = document.querySelectorAll('.animate-float');
      const moveX = (e.clientX - window.innerWidth / 2) * 0.01;
      const moveY = (e.clientY - window.innerHeight / 2) * 0.01;
      
      icons.forEach((icon, index) => {
        const speed = (index + 1) * 0.5;
        (icon as HTMLElement).style.transform = `translate(${moveX * speed}px, ${moveY * speed}px)`;
      });
    };

    document.addEventListener('mousemove', handleMouseMove);
    return () => document.removeEventListener('mousemove', handleMouseMove);
  }, []);

  return (
    <section id="contact" className="w-full min-h-screen pt-24 pb-24 bg-[#121214] text-gray-200 overflow-hidden relative">
      {/* Background Ambient Glows */}
      <div className="absolute top-40 -left-40 w-[600px] h-[600px] rounded-full bg-[#E04902]/5 blur-[150px] pointer-events-none" />
      <div className="absolute bottom-20 -right-40 w-[600px] h-[600px] rounded-full bg-[#E04902]/5 blur-[150px] pointer-events-none" />

      <style>{`
        @keyframes float-anim {
            0% { transform: translateY(0px) rotate(0deg); }
            50% { transform: translateY(-20px) rotate(5deg); }
            100% { transform: translateY(0px) rotate(0deg); }
        }
        .float-keyframe {
            animation: float-anim 6s ease-in-out infinite;
        }
        .glass-card-contact {
            background: #18181B;
            border: 1px solid #27272A;
        }
        .glass-card-contact:hover {
            border-color: rgba(224, 73, 2, 0.4);
        }
      `}</style>

      <div className="max-w-7xl mx-auto px-6 relative z-10">
        
        {/* Header */}
        <div className="text-center md:text-left mb-16">
          <h2 className="text-4xl md:text-6xl font-extrabold text-white tracking-tight mb-4 uppercase">
            Ponte en <span className="text-[#E04902]">Contacto</span>
          </h2>
          <div className="h-1 w-20 bg-[#E04902] rounded-full shadow-[0_0_12px_#E04902] mb-6 md:mx-0 mx-auto"></div>
          <p className="text-lg text-[#A1A1AA] max-w-xl">
            ¿Tienes un proyecto en mente o simplemente quieres saludar? Déjame un mensaje y te responderé lo antes posible.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-start">
          
          {/* Form Section */}
          <div className="lg:col-span-7 w-full">
            <div className="w-full bg-[#18181B] p-8 md:p-10 rounded-3xl shadow-2xl border border-[#27272A] hover:border-[#E04902]/30 transition-all duration-300 flex flex-col justify-center relative overflow-hidden">
              <div className="absolute top-0 left-0 right-0 h-[1px] bg-gradient-to-r from-transparent via-[#E04902]/40 to-transparent"></div>
              
              <form onSubmit={handleSubmit} className="flex flex-col gap-6">
                <div className="flex flex-col gap-2 group relative">
                  <label className="text-sm font-semibold text-gray-400 px-1 transition-colors group-focus-within:text-[#E04902]">Nombre</label>
                  <input 
                    type="text" 
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="¿Cómo te llamas?" 
                    className="w-full bg-[#121214] border border-[#27272A] rounded-xl px-5 py-3.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-[#E04902]/30 focus:border-[#E04902] transition-all duration-300 hover:border-gray-600" 
                  />
                </div>
                <div className="flex flex-col gap-2 group relative">
                  <label className="text-sm font-semibold text-gray-400 px-1 transition-colors group-focus-within:text-[#E04902]">Email</label>
                  <input 
                    type="email" 
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="tu@correo.com" 
                    className="w-full bg-[#121214] border border-[#27272A] rounded-xl px-5 py-3.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-[#E04902]/30 focus:border-[#E04902] transition-all duration-300 hover:border-gray-600" 
                  />
                </div>
                <div className="flex flex-col gap-2 group relative">
                  <label className="text-sm font-semibold text-gray-400 px-1 transition-colors group-focus-within:text-[#E04902]">Asunto</label>
                  <input 
                    type="text" 
                    required
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder="¿De qué trata tu mensaje?" 
                    className="w-full bg-[#121214] border border-[#27272A] rounded-xl px-5 py-3.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-[#E04902]/30 focus:border-[#E04902] transition-all duration-300 hover:border-gray-600" 
                  />
                </div>
                <div className="flex flex-col gap-2 group relative">
                  <label className="text-sm font-semibold text-gray-400 px-1 transition-colors group-focus-within:text-[#E04902]">Mensaje</label>
                  <textarea 
                    required
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Escribe tu idea aquí... ¡Hablemos!" 
                    rows={4} 
                    className="w-full bg-[#121214] border border-[#27272A] rounded-xl px-5 py-3.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-[#E04902]/30 focus:border-[#E04902] transition-all duration-300 hover:border-gray-600 resize-none"
                  ></textarea>
                </div>
                <button 
                  type="submit" 
                  className="bg-[#E04902] hover:bg-[#FF5E14] text-white font-bold text-lg py-3.5 mt-2 rounded-xl shadow-lg shadow-[#E04902]/25 hover:shadow-[#E04902]/40 hover:-translate-y-0.5 transition-all flex items-center justify-center gap-2 cursor-pointer"
                >
                  Enviar Mensaje
                </button>
                {isSent && <p className="text-[#E04902] text-center text-sm font-medium bg-[#E04902]/10 py-2 rounded-md">¡Mensaje enviado con éxito!</p>}
                {error && <p className="text-red-400 text-center text-sm font-medium bg-red-400/10 py-2 rounded-md">{error}</p>}
              </form>
            </div>
          </div>

          {/* Interactive Solar-System Floating Icons */}
          <div className="lg:col-span-5 w-full flex flex-col items-center">
            <div className="w-full h-[480px] bg-[#18181B] rounded-3xl border border-[#27272A] p-6 relative flex items-center justify-center overflow-hidden shadow-2xl">
              <div className="absolute top-0 left-0 right-0 h-[1px] bg-gradient-to-r from-transparent via-[#E04902]/30 to-transparent"></div>
              
              {/* Subtle background tech grid */}
              <div className="absolute inset-0 opacity-5 pointer-events-none" style={{ backgroundImage: 'radial-gradient(circle, #E04902 1.5px, transparent 1.5px)', backgroundSize: '30px 30px' }}></div>
              
              {/* Soft Center Glow */}
              <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[300px] h-[300px] rounded-full bg-[#E04902]/5 blur-[80px] pointer-events-none"></div>

              {/* Floating Social Icons */}
              <div className="relative w-full h-full">
                
                {/* Github */}
                <a href="https://github.com/Yh0N" target="_blank" rel="noopener noreferrer" 
                   className="animate-float float-keyframe absolute top-12 left-12 p-4 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                   style={{ animationDelay: '0s' }}>
                  <FaGithub className="text-[#E04902] text-4xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">GITHUB</span>
                </a>

                {/* Gmail */}
                <a href="mailto:fredymoran170@gmail.com" 
                   className="animate-float float-keyframe absolute top-16 right-16 p-4 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                   style={{ animationDelay: '1s' }}>
                  <SiGmail className="text-[#E04902] text-4xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">GMAIL</span>
                </a>

                {/* Whatsapp */}
                <a href="https://api.whatsapp.com/send?phone=573133857361" target="_blank" rel="noopener noreferrer" 
                   className="animate-float float-keyframe absolute top-1/2 left-8 -translate-y-1/2 p-3.5 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                   style={{ animationDelay: '2s' }}>
                  <FaWhatsapp className="text-[#E04902] text-3xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">WHATSAPP</span>
                </a>

                {/* Instagram */}
                <a href="https://www.instagram.com/jhoxn_mx/" target="_blank" rel="noopener noreferrer" 
                   className="animate-float float-keyframe absolute top-1/2 right-10 -translate-y-1/2 p-3.5 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                   style={{ animationDelay: '1.5s' }}>
                  <FiInstagram className="text-[#E04902] text-3xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">INSTAGRAM</span>
                </a>

                {/* X */}
                <a href="https://twitter.com/" target="_blank" rel="noopener noreferrer" 
                   className="animate-float float-keyframe absolute bottom-16 left-24 p-3.5 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                   style={{ animationDelay: '3s' }}>
                  <FaXTwitter className="text-[#E04902] text-3xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">X</span>
                </a>

                {/* Facebook */}
                <a href="https://www.facebook.com/profile.php?id=100025983790514" target="_blank" rel="noopener noreferrer" 
                   className="animate-float float-keyframe absolute bottom-14 right-20 p-3.5 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                   style={{ animationDelay: '2.5s' }}>
                  <FaFacebookF className="text-[#E04902] text-3xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">FACEBOOK</span>
                </a>

                {/* Colombia */}
                <div className="animate-float float-keyframe absolute top-4 left-1/2 -translate-x-1/2 p-3 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                     style={{ animationDelay: '0.5s' }}>
                  <IoLocationSharp className="text-[#E04902] text-3xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">COLOMBIA</span>
                </div>

                {/* Phone */}
                <a href="tel:+573059836050" 
                   className="animate-float float-keyframe absolute bottom-4 left-1/2 -translate-x-1/2 p-3 rounded-2xl glass-card-contact transition-all duration-300 hover:scale-125 group cursor-pointer shadow-lg"
                   style={{ animationDelay: '1.2s' }}>
                  <FaPhoneAlt className="text-[#E04902] text-2xl opacity-80 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-7 left-1/2 -translate-x-1/2 text-xs font-mono text-[#E04902] opacity-0 group-hover:opacity-100 transition-all transform translate-y-2 group-hover:translate-y-0 bg-[#121214] px-3 py-1 rounded-full border border-[#E04902]/30 whitespace-nowrap">+57 305 9836050</span>
                </a>

              </div>
            </div>
          </div>

        </div>

        {/* Bottom Quick Contact Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-16">
          <div className="bg-[#18181B] border border-[#27272A] p-8 rounded-2xl text-center transition-all duration-300 hover:-translate-y-1 hover:border-[#E04902] hover:shadow-[0_10px_30px_rgba(224,73,2,0.12)] group">
            <IoLocationSharp className="text-[#E04902] text-4xl mb-4 mx-auto group-hover:scale-110 transition-transform" />
            <h3 className="font-bold text-white text-lg mb-1">Ubicación</h3>
            <p className="text-[#A1A1AA] text-sm">Pasto, Nariño, Colombia</p>
          </div>

          <div className="bg-[#18181B] border border-[#27272A] p-8 rounded-2xl text-center transition-all duration-300 hover:-translate-y-1 hover:border-[#E04902] hover:shadow-[0_10px_30px_rgba(224,73,2,0.12)] group">
            <FiInstagram className="text-[#E04902] text-4xl mb-4 mx-auto group-hover:scale-110 transition-transform" />
            <h3 className="font-bold text-white text-lg mb-1">Instagram</h3>
            <p className="text-[#A1A1AA] text-sm">@jhoxn_mx</p>
          </div>

          <div className="bg-[#18181B] border border-[#27272A] p-8 rounded-2xl text-center transition-all duration-300 hover:-translate-y-1 hover:border-[#E04902] hover:shadow-[0_10px_30px_rgba(224,73,2,0.12)] group">
            <FaGithub className="text-[#E04902] text-4xl mb-4 mx-auto group-hover:scale-110 transition-transform" />
            <h3 className="font-bold text-white text-lg mb-1">GitHub</h3>
            <p className="text-[#A1A1AA] text-sm">github.com/Yh0N</p>
          </div>
        </div>

      </div>
    </section>
  );
};

export default Contact;
