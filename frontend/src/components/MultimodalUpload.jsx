import { useState } from 'react';
import { Image as ImageIcon, Loader2, Mic, Plus, RotateCcw, Trash2 } from 'lucide-react';
import { ANALYSIS_STAGES } from '../hooks/useAnalysisProgress';

const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
const MAX_AUDIO_BYTES = 20 * 1024 * 1024;

const CONTEXT_PRESETS = [
  'Lectura en voz alta',
  'Dictado de palabras',
  'Copia guiada',
];

const KIND_LABELS = {
  text: 'Texto',
  image: 'Foto',
  audio: 'Audio',
};

export default function MultimodalUpload({
  selectedStudentId,
  onSubmitAssessment,
  isSubmitting,
  analysisStageIndex = 0,
}) {
  const [activeTab, setActiveTab] = useState('text');
  const [textInput, setTextInput] = useState('');
  const [teacherContext, setTeacherContext] = useState('');
  const [evidenceQueue, setEvidenceQueue] = useState([]);
  const [validationError, setValidationError] = useState('');

  function addTextEvidence() {
    setValidationError('');
    if (!textInput.trim()) {
      setValidationError('Escribe una muestra de texto antes de añadirla.');
      return;
    }
    setEvidenceQueue((prev) => [
      ...prev,
      {
        localId: crypto.randomUUID(),
        kind: 'text',
        text: textInput.trim(),
      },
    ]);
    setTextInput('');
  }

  function handleImageSelect(e) {
    setValidationError('');
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    if (!['image/jpeg', 'image/png'].includes(file.type)) {
      setValidationError('Formato no compatible. Selecciona una imagen JPG o PNG.');
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setValidationError('La imagen supera el límite de 10 MB.');
      return;
    }

    setEvidenceQueue((prev) => [
      ...prev,
      {
        localId: crypto.randomUUID(),
        kind: 'image',
        file_name: file.name,
        media_type: file.type,
        size: file.size,
        file,
      },
    ]);
  }

  function addMockUnreadableDrawing() {
    setValidationError('');
    const mockFile = new File([''], 'dibujo_sin_texto_aula.png', {
      type: 'image/png',
    });
    setEvidenceQueue((prev) => [
      ...prev,
      {
        localId: crypto.randomUUID(),
        kind: 'image',
        file_name: mockFile.name,
        media_type: mockFile.type,
        size: 148200,
        file: mockFile,
      },
    ]);
  }

  function handleAudioSelect(e) {
    setValidationError('');
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    const isMp3 =
      file.type === 'audio/mpeg' ||
      file.type === 'audio/mp3' ||
      file.name.toLowerCase().endsWith('.mp3');

    if (!isMp3) {
      setValidationError('Formato no compatible. Selecciona un audio MP3.');
      return;
    }
    if (file.size > MAX_AUDIO_BYTES) {
      setValidationError('El audio supera el límite de 20 MB.');
      return;
    }

    setEvidenceQueue((prev) => [
      ...prev,
      {
        localId: crypto.randomUUID(),
        kind: 'audio',
        file_name: file.name,
        media_type: file.type || 'audio/mpeg',
        size: file.size,
        file,
      },
    ]);
  }

  function removeEvidence(localId) {
    setEvidenceQueue((prev) => prev.filter((item) => item.localId !== localId));
  }

  function clearAll() {
    setEvidenceQueue([]);
    setTextInput('');
    setTeacherContext('');
    setValidationError('');
  }

  async function submitForm(e) {
    if (e) e.preventDefault();
    setValidationError('');

    if (!selectedStudentId) {
      setValidationError('Selecciona un alumno antes de continuar.');
      return;
    }

    const finalEvidence = [...evidenceQueue];
    if (activeTab === 'text' && textInput.trim()) {
      finalEvidence.push({
        localId: crypto.randomUUID(),
        kind: 'text',
        text: textInput.trim(),
      });
    }

    if (finalEvidence.length === 0) {
      setValidationError(
        'Añade al menos una evidencia (texto, foto de cuaderno o audio de lectura).'
      );
      return;
    }

    const textParts = finalEvidence
      .filter((item) => item.kind === 'text')
      .map((item) => item.text);
    const fileItems = finalEvidence
      .filter((item) => item.kind !== 'text' && item.file)
      .map((item) => item.file);

    await onSubmitAssessment({
      student_id: selectedStudentId,
      text: textParts.length > 0 ? textParts.join('\n\n') : undefined,
      teacher_context: teacherContext.trim() || undefined,
      files: fileItems,
    });

    setEvidenceQueue([]);
    setTextInput('');
    setTeacherContext('');
  }

  function handleKeyDown(e) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && !isSubmitting) {
      submitForm();
    }
  }

  const tabs = [
    { id: 'text', label: 'Texto' },
    { id: 'image', label: 'Foto de cuaderno' },
    { id: 'audio', label: 'Audio de lectura' },
  ];

  const hasContent =
    evidenceQueue.length > 0 || textInput.trim() || teacherContext.trim();

  return (
    <div className="flex flex-1 flex-col pt-5">
      <div className="mb-3 flex items-baseline justify-between">
        <h2 className="font-serif text-lg font-semibold text-[#1C1917] dark:text-[#FAF7F2]">
          Captura de evidencia
        </h2>
        {hasContent && (
          <button
            type="button"
            onClick={clearAll}
            className="inline-flex items-center gap-1 text-xs text-[#57534E] hover:text-[#1C1917] dark:text-[#A8A29E] cursor-pointer"
          >
            <RotateCcw className="h-3 w-3" />
            Limpiar
          </button>
        )}
      </div>

      {/* Pestañas limpias subrayadas */}
      <div className="mb-5 flex gap-5 border-b border-[#E2DDD4] dark:border-[#2E2924]">
        {tabs.map((tab) => {
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setActiveTab(tab.id);
                setValidationError('');
              }}
              className={`-mb-px border-b-2 pb-2.5 text-xs font-medium transition-colors cursor-pointer ${
                active
                  ? 'border-[#0F6E73] text-[#0F6E73] dark:border-teal-300 dark:text-teal-300'
                  : 'border-transparent text-[#57534E] hover:text-[#1C1917] dark:text-[#A8A29E] dark:hover:text-[#FAF7F2]'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <form
        onSubmit={submitForm}
        onKeyDown={handleKeyDown}
        className="flex flex-1 flex-col justify-between space-y-5"
      >
        <div className="space-y-5">
          {activeTab === 'text' && (
            <div className="space-y-2.5">
              <textarea
                rows={6}
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder="Transcribe aquí la lectura o escritura del alumno..."
                className="w-full resize-y border-b border-[#D6CEC2] bg-[#FAF7F2] p-4 font-serif text-sm leading-relaxed text-[#1C1917] placeholder:font-sans placeholder:text-[#A8A29E] focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2]"
              />
              <div className="flex items-center justify-between">
                <span className="text-[11px] text-[#57534E] dark:text-[#A8A29E]">
                  Ctrl + Enter para analizar
                </span>
                <button
                  type="button"
                  onClick={addTextEvidence}
                  className="inline-flex items-center gap-1 text-xs font-medium text-[#0F6E73] hover:text-[#0A5256] dark:text-emerald-400 cursor-pointer"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Añadir nota a la sesión
                </button>
              </div>
            </div>
          )}

          {activeTab === 'image' && (
            <div className="space-y-3">
              <label className="flex cursor-pointer flex-col items-center justify-center border border-dashed border-[#C7BFB3] bg-[#FAF7F2] px-4 py-8 text-center transition hover:border-[#0F6E73] dark:border-[#3A342E] dark:bg-[#171513]">
                <ImageIcon className="mb-2 h-6 w-6 text-[#0F6E73] dark:text-emerald-400" />
                <span className="text-sm font-medium text-[#1C1917] dark:text-[#FAF7F2]">
                  Seleccionar foto del cuaderno (JPG o PNG)
                </span>
                <span className="mt-1 text-xs text-[#57534E] dark:text-[#A8A29E]">
                  Hasta 10 MB · Escritura manuscrita o dictado
                </span>
                <input
                  type="file"
                  accept="image/jpeg,image/png,.jpg,.jpeg,.png"
                  onChange={handleImageSelect}
                  className="hidden"
                />
              </label>

              <button
                type="button"
                onClick={addMockUnreadableDrawing}
                className="w-full border-l-4 border-[#C2410C] bg-[#FFEDD5] px-3 py-2 text-left text-xs font-medium text-[#C2410C] transition hover:opacity-90 cursor-pointer"
              >
                Probar alerta: adjuntar dibujo sin texto legible
              </button>
            </div>
          )}

          {activeTab === 'audio' && (
            <label className="flex cursor-pointer flex-col items-center justify-center border border-dashed border-[#C7BFB3] bg-[#FAF7F2] px-4 py-8 text-center transition hover:border-[#0F6E73] dark:border-[#3A342E] dark:bg-[#171513]">
              <Mic className="mb-2 h-6 w-6 text-[#0F6E73] dark:text-emerald-400" />
              <span className="text-sm font-medium text-[#1C1917] dark:text-[#FAF7F2]">
                Seleccionar grabación de lectura (MP3)
              </span>
              <span className="mt-1 text-xs text-[#57534E] dark:text-[#A8A29E]">
                Hasta 20 MB · Lectura en voz alta
              </span>
              <input
                type="file"
                accept="audio/mpeg,.mp3"
                onChange={handleAudioSelect}
                className="hidden"
              />
            </label>
          )}

          {evidenceQueue.length > 0 && (
            <div className="border-t border-[#E2DDD4] pt-3 dark:border-[#2E2924]">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#57534E] dark:text-[#A8A29E]">
                Adjuntos en sesión ({evidenceQueue.length})
              </p>
              <ul className="divide-y divide-[#E2DDD4] dark:divide-[#2E2924]">
                {evidenceQueue.map((item) => (
                  <li
                    key={item.localId}
                    className="flex items-center justify-between gap-2 py-2 text-xs"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="font-semibold text-[#0F6E73] dark:text-emerald-400">
                        [{KIND_LABELS[item.kind]}]
                      </span>
                      <span className="truncate text-[#1C1917] dark:text-[#FAF7F2]">
                        {item.kind === 'text' ? item.text : item.file_name}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => removeEvidence(item.localId)}
                      aria-label="Quitar evidencia"
                      className="shrink-0 p-1 text-[#57534E] hover:text-[#C2410C] cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="space-y-2 border-t border-[#E2DDD4] pt-4 dark:border-[#2E2924]">
            <label className="block text-xs font-medium text-[#57534E] dark:text-[#A8A29E]">
              Contexto de la actividad (opcional)
            </label>
            <input
              type="text"
              value={teacherContext}
              onChange={(e) => setTeacherContext(e.target.value)}
              placeholder="Ej. Lectura compartida en grupo pequeño"
              className="w-full border-b border-[#D6CEC2] bg-[#FAF7F2] px-3 py-2 text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:border-[#0F6E73] focus:outline-none dark:border-[#3A342E] dark:bg-[#171513] dark:text-[#FAF7F2]"
            />
            <div className="flex flex-wrap gap-3 pt-1">
              {CONTEXT_PRESETS.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setTeacherContext(preset)}
                  className="text-[11px] text-[#57534E] underline decoration-[#D6CEC2] underline-offset-4 hover:text-[#0F6E73] dark:text-[#A8A29E] cursor-pointer"
                >
                  + {preset}
                </button>
              ))}
            </div>
          </div>

          {validationError && (
            <div
              role="alert"
              className="flex items-center justify-between gap-2 border-l-4 border-[#C2410C] bg-[#FFEDD5] px-3 py-2 text-xs text-[#C2410C]"
            >
              <span>{validationError}</span>
              <button
                type="button"
                onClick={() => setValidationError('')}
                className="font-semibold underline cursor-pointer"
              >
                Cerrar
              </button>
            </div>
          )}
        </div>

        <div className="space-y-2.5">
          {isSubmitting && (
            <div
              role="status"
              aria-live="polite"
              className="space-y-1.5 border-l-2 border-[#0F6E73] bg-[#FAF7F2] px-3 py-2 dark:border-teal-400 dark:bg-[#171513]"
            >
              <div className="flex items-center justify-between text-[11px] font-medium text-[#0F6E73] dark:text-teal-300">
                <span>
                  Paso {analysisStageIndex + 1} de {ANALYSIS_STAGES.length}
                </span>
                <span>
                  {Math.round(((analysisStageIndex + 1) / ANALYSIS_STAGES.length) * 100)}%
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden bg-[#E2DDD4] dark:bg-[#2E2924]">
                <div
                  className="h-full bg-[#0F6E73] transition-all duration-500 ease-out dark:bg-teal-400"
                  style={{
                    width: `${((analysisStageIndex + 1) / ANALYSIS_STAGES.length) * 100}%`,
                  }}
                />
              </div>
              <p className="text-[11px] text-[#57534E] dark:text-[#A8A29E]">
                {ANALYSIS_STAGES[analysisStageIndex]?.detail}
              </p>
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex w-full items-center justify-center gap-2 bg-[#0F6E73] px-5 py-3 text-sm font-medium text-white transition hover:bg-[#0A5256] disabled:cursor-wait disabled:opacity-90 cursor-pointer"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>{ANALYSIS_STAGES[analysisStageIndex]?.label || 'Analizando evidencias...'}</span>
              </>
            ) : (
              'Analizar evidencias'
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
