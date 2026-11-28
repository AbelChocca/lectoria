import { useEffect, useState } from 'react';

export const ANALYSIS_STAGES = [
  {
    label: 'Recibiendo evidencias...',
    detail: 'Preparando texto, imágenes o audio para su lectura.',
  },
  {
    label: 'Analizando evidencia...',
    detail: 'Extrayendo el contenido de la muestra del estudiante.',
  },
  {
    label: 'Revisando errores y patrones...',
    detail: 'Identificando posibles dificultades de lectura o escritura.',
  },
  {
    label: 'Preparando observaciones...',
    detail: 'Organizando los hallazgos para tu revisión docente.',
  },
];

export const WORKSHEET_STAGES = [
  {
    label: 'Recopilando hallazgos validados...',
    detail: 'Tomando las observaciones confirmadas del estudiante.',
  },
  {
    label: 'Diseñando actividades adaptadas...',
    detail: 'Estructurando ejercicios de lectura y escritura según el nivel.',
  },
  {
    label: 'Maquetando ficha imprimible...',
    detail: 'Organizando consignas, espacios de práctica y diseño pedagógico.',
  },
  {
    label: 'Generando documento PDF...',
    detail: 'Preparando la ficha lista para previsualizar y descargar.',
  },
];

/**
 * Advances through simulated progress stages while an async operation is in flight.
 */
export function useAnalysisProgress(
  isActive,
  stageCount = ANALYSIS_STAGES.length,
  intervalMs = 2000
) {
  const [stageIndex, setStageIndex] = useState(0);

  useEffect(() => {
    if (!isActive || stageCount <= 0) return undefined;

    const timer = setInterval(() => {
      setStageIndex((prev) => (prev < stageCount - 1 ? prev + 1 : prev));
    }, intervalMs);

    return () => {
      clearInterval(timer);
      setStageIndex(0);
    };
  }, [isActive, stageCount, intervalMs]);

  return stageIndex;
}
