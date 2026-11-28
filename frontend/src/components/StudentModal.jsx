import { useEffect, useState } from 'react';
import { X } from 'lucide-react';

export default function StudentModal({ isOpen, onClose, onCreateStudent, isCreating }) {
  const [displayName, setDisplayName] = useState('');
  const [gradeLevel, setGradeLevel] = useState('2.º primaria');
  const [notes, setNotes] = useState('');
  const [formError, setFormError] = useState('');

  useEffect(() => {
    if (!isOpen) return;
    function onKeyDown(e) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError('');
    if (!displayName.trim() || !gradeLevel.trim()) {
      setFormError('Indica un alias identificativo y el nivel escolar.');
      return;
    }
    try {
      await onCreateStudent({
        display_name: displayName.trim(),
        grade_level: gradeLevel.trim(),
        notes: notes.trim(),
      });
      setDisplayName('');
      setNotes('');
      onClose();
    } catch (err) {
      setFormError(
        err?.response?.data?.error?.message ||
          err.message ||
          'No se pudo registrar el estudiante.'
      );
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Registrar nuevo alumno"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C1917]/40 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md border border-[#E2DDD4] bg-[#FAF7F2] p-6 shadow-lg dark:border-[#2E2924] dark:bg-[#1E1B18]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[#E2DDD4] pb-3 dark:border-[#2E2924]">
          <h3 className="font-serif text-lg font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
            Registrar nuevo alumno
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar"
            className="p-1 text-[#57534E] hover:text-[#1C1917] dark:text-[#A8A29E] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Nombre o alias interno
            </label>
            <input
              type="text"
              autoFocus
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Ej. Estudiante de prueba C"
              className="w-full border-b border-[#D6CEC2] bg-white/70 px-3 py-2 text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2]"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Grado / Nivel escolar
            </label>
            <input
              type="text"
              value={gradeLevel}
              onChange={(e) => setGradeLevel(e.target.value)}
              placeholder="Ej. 2.º primaria"
              className="w-full border-b border-[#D6CEC2] bg-white/70 px-3 py-2 text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2]"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Observación inicial (opcional)
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Observación pedagógica ficticia..."
              className="w-full border-b border-[#D6CEC2] bg-white/70 px-3 py-2 text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2]"
            />
          </div>

          {formError && (
            <p className="border-l-4 border-[#C2410C] bg-[#FFEDD5] px-3 py-2 text-xs text-[#C2410C]">
              {formError}
            </p>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-[#57534E] hover:text-[#1C1917] dark:text-[#A8A29E] cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isCreating}
              className="bg-[#0F6E73] px-5 py-2 text-sm font-medium text-[#FAF7F2] transition hover:bg-[#0A5256] disabled:opacity-60 cursor-pointer"
            >
              {isCreating ? 'Guardando...' : 'Guardar alumno'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
