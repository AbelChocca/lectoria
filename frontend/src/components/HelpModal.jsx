import { useEffect } from 'react';
import { X } from 'lucide-react';

export default function HelpModal({ isOpen, onClose }) {
  useEffect(() => {
    if (!isOpen) return;
    function onKeyDown(e) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const steps = [
    {
      num: '1.',
      title: 'Cuaderno de captura',
      desc: 'Anota texto del estudiante o adjunta una foto de su cuaderno (JPG/PNG, máx. 10 MB) o un audio de lectura (MP3, máx. 20 MB).',
    },
    {
      num: '2.',
      title: 'Revisión de evidencia',
      desc: 'Contrasta las observaciones pedagógicas propuestas, selecciona las pertinentes y añade tus notas de aula.',
    },
    {
      num: '3.',
      title: 'Ficha de práctica PDF',
      desc: 'Genera e imprime una hoja de trabajo personalizada a partir de los hallazgos validados.',
    },
    {
      num: '4.',
      title: 'Historial y reingesta',
      desc: 'Sube la ficha completada por el estudiante para dar continuidad al proceso formativo.',
    },
  ];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Guía rápida"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C1917]/40 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg border border-[#E5DFD5] bg-[#FAF8F5] p-6 shadow-lg dark:border-[#2E2924] dark:bg-[#1E1B18]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[#E5DFD5] pb-3 dark:border-[#2E2924]">
          <h2 className="font-serif text-lg font-semibold text-[#1C1917] dark:text-[#F5F2EB]">
            Guía de uso en el aula
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar ayuda"
            className="p-1 text-[#57534E] hover:text-[#1C1917] dark:text-[#A8A29E] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <ol className="mt-4 divide-y divide-[#E5DFD5] dark:divide-[#2E2924]">
          {steps.map((step) => (
            <li key={step.num} className="py-3 first:pt-0 last:pb-0">
              <p className="font-serif text-sm font-semibold text-[#1E4D3B] dark:text-emerald-400">
                {step.num} {step.title}
              </p>
              <p className="mt-1 text-xs leading-relaxed text-[#57534E] dark:text-[#A8A29E]">
                {step.desc}
              </p>
            </li>
          ))}
        </ol>

        <p className="mt-5 border-t border-[#E5DFD5] pt-3 text-xs text-[#57534E] dark:border-[#2E2924] dark:text-[#A8A29E]">
          Atajos de teclado: <strong>Ctrl + Enter</strong> para analizar · <strong>Esc</strong> para cerrar ventanas.
        </p>
      </div>
    </div>
  );
}
