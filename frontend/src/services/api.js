import axios from "axios";

export const API_ORIGIN =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export const API_BASE_URL = `${API_ORIGIN}/api/v1`;
export const USE_MOCK = false;

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 0,
  headers: {
    "Content-Type": "application/json",
  },
});

export function isTimeoutError(err) {
  return (
    err?.code === "ECONNABORTED" ||
    err?.code === "ETIMEDOUT" ||
    Boolean(err?.message && err.message.toLowerCase().includes("timeout"))
  );
}

// ---------------------------------------------------------------------------
// Estado en memoria para modo simulado (USE_MOCK = true)
// Alineado 100 % con domain/schemas.py y api/assessments.py
// ---------------------------------------------------------------------------

const INITIAL_STUDENT_ID = "11111111-1111-4111-8111-111111111111";
const INITIAL_ASSESSMENT_ID = "22222222-2222-4222-8222-222222222222";
const INITIAL_WORKSHEET_ID = "33333333-3333-4333-8333-333333333333";
const INITIAL_EVIDENCE_1_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1";
const INITIAL_EVIDENCE_2_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2";

const mockDb = {
  students: [
    {
      id: INITIAL_STUDENT_ID,
      display_name: "Estudiante de prueba A",
      grade_level: "2.º primaria",
      notes: "Observación ficticia: lectura en voz alta en progreso.",
      created_at: "2026-11-27T12:00:00Z",
    },
    {
      id: "44444444-4444-4444-8444-444444444444",
      display_name: "Estudiante de prueba B",
      grade_level: "1.º primaria",
      notes: "Observación ficticia: práctica de trazo y segmentación silábica.",
      created_at: "2026-11-26T15:30:00Z",
    },
  ],
  assessments: [
    {
      id: INITIAL_ASSESSMENT_ID,
      student_id: INITIAL_STUDENT_ID,
      status: "confirmed",
      findings: [
        {
          category: "Decodificación silábica",
          observation:
            'Lee con precisión palabras bisílabas directas; presenta pausas breves al abordar grupos consonánticos trabados (ej. "bra", "pla").',
          evidence_ids: [INITIAL_EVIDENCE_1_ID],
          supporting_excerpt: 'Lectura pausada en "brazo" y "plato".',
          comparison_to_reference: false,
          reference_excerpt: null,
          source_refs: ["REF-FLUIDEZ-03"],
        },
        {
          category: "Segmentación y espaciado",
          observation:
            "Mantiene direccionalidad izquierda-derecha y separa la mayoría de las palabras funcionales en copia guiada.",
          evidence_ids: [INITIAL_EVIDENCE_2_ID],
          supporting_excerpt:
            "Espaciado regular entre artículos y sustantivos.",
          comparison_to_reference: false,
          reference_excerpt: null,
          source_refs: ["REF-ESCRITURA-02"],
        },
      ],
      evidence: [
        {
          id: INITIAL_EVIDENCE_1_ID,
          kind: "audio",
          media_type: "audio/mpeg",
          extracted_content: {
            instructions_text: null,
            response_text: "El brazo del plato grande.",
            unclassified_content: null,
            extraction_confidence: "clear",
            observations: [],
            warnings: [],
            requires_teacher_review: true,
          },
        },
      ],
      warnings: [],
      task_instructions: "Lectura en voz alta",
      requires_teacher_review: true,
      created_at: "2026-11-27T13:15:00Z",
    },
  ],
  worksheets: [
    {
      id: INITIAL_WORKSHEET_ID,
      assessment_id: INITIAL_ASSESSMENT_ID,
      status: "ready",
      created_at: "2026-11-27T13:20:00Z",
      plan: {
        objective:
          "Reforzar la fluidez en grupos consonánticos trabados (bl, br, pl, pr).",
        instructions:
          "Incluir espacio para observaciones y práctica de sílabas trabadas.",
        exercises: [
          {
            prompt:
              "Lee en voz alta y rodea la sílaba trabada: brazo, plato, blusa, prado.",
            response_lines: 4,
            expected_answer: null,
            source_ids: ["REF-FLUIDEZ-03"],
          },
          {
            prompt: "Copia dos oraciones usando las palabras anteriores.",
            response_lines: 5,
            expected_answer: null,
            source_ids: ["REF-ESCRITURA-02"],
          },
        ],
        source_ids: ["REF-FLUIDEZ-03", "REF-ESCRITURA-02"],
      },
    },
  ],
  submissions: [],
};

function generateUuid() {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function nowIsoUtc() {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

function simulateDelay(ms = 350) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function createApiError(code, message) {
  const err = new Error(message);
  err.response = {
    data: {
      error: {
        code,
        message,
      },
    },
  };
  return err;
}

function isUnreadableDrawingName(name = "") {
  const lower = name.toLowerCase();
  return (
    lower.includes("dibujo") ||
    lower.includes("drawing") ||
    lower.includes("sin_texto") ||
    lower.includes("sin-texto") ||
    lower.includes("ilustracion")
  );
}

function buildMockAssessmentData({
  text,
  files,
  teacher_context,
  task_instructions,
}) {
  const findings = [];
  const processedEvidence = [];
  const warnings = [];

  if (text && text.trim()) {
    const evId = generateUuid();
    processedEvidence.push({
      id: evId,
      kind: "text",
      media_type: "text/plain",
      extracted_content: {
        instructions_text: task_instructions || null,
        response_text: text.trim(),
        unclassified_content: null,
        extraction_confidence: "clear",
        observations: [],
        warnings: [],
        requires_teacher_review: true,
      },
    });
    findings.push({
      category: "Producción escrita y coherencia",
      observation:
        text.trim().length > 40
          ? "Construye oraciones simples con sentido completo y vocabulario acorde al nivel; conviene reforzar el uso de mayúscula inicial y punto final."
          : "Registra palabras y frases breves comprensibles; se sugiere ampliar con conectores sencillos en el contexto de aula.",
      evidence_ids: [evId],
      supporting_excerpt: text.trim().slice(0, 120),
      comparison_to_reference: false,
      reference_excerpt: null,
      source_refs: ["REF-ESCRITURA-02"],
    });
  }

  for (const item of files || []) {
    const evId = generateUuid();
    const fileName = item.name || item.file_name || "archivo";
    const mediaType =
      item.type || item.media_type || "application/octet-stream";
    const isAudio =
      mediaType.startsWith("audio/") || fileName.toLowerCase().endsWith(".mp3");
    const kind = isAudio ? "audio" : "image";

    if (kind === "image" && isUnreadableDrawingName(fileName)) {
      const warnMsg =
        "Se detectó una imagen o dibujo sin texto legible suficiente para extraer hallazgos de lectoescritura.";
      warnings.push(warnMsg);
      processedEvidence.push({
        id: evId,
        kind: "image",
        media_type: mediaType,
        extracted_content: {
          instructions_text: null,
          response_text: null,
          unclassified_content: fileName,
          extraction_confidence: "uncertain",
          observations: [],
          warnings: [warnMsg],
          requires_teacher_review: true,
        },
      });
      continue;
    }

    processedEvidence.push({
      id: evId,
      kind,
      media_type: mediaType,
      extracted_content: {
        instructions_text: task_instructions || null,
        response_text: `Contenido extraído de ${fileName}`,
        unclassified_content: null,
        extraction_confidence: "clear",
        observations: [],
        warnings: [],
        requires_teacher_review: true,
      },
    });

    if (kind === "image") {
      findings.push({
        category: "Trazado y correspondencia grafema-fonema",
        observation: `En la muestra manuscrita (${fileName}) se observa trazo legible con ligera fluctuación en renglón base y adecuada asociación consonante-vocal.`,
        evidence_ids: [evId],
        supporting_excerpt: `Muestra visual: ${fileName}`,
        comparison_to_reference: false,
        reference_excerpt: null,
        source_refs: ["REF-GRAFIA-01"],
      });
    } else {
      findings.push({
        category: "Fluidez y prosodia en lectura oral",
        observation: `En el registro de audio (${fileName}) mantiene ritmo constante en palabras conocidas, con autocorrección ocasional en palabras polisílabas.`,
        evidence_ids: [evId],
        supporting_excerpt: `Registro oral: ${fileName}`,
        comparison_to_reference: false,
        reference_excerpt: null,
        source_refs: ["REF-FLUIDEZ-03"],
      });
    }
  }

  if (teacher_context && teacher_context.trim() && findings.length > 0) {
    findings[0] = {
      ...findings[0],
      observation: `${findings[0].observation} Contexto considerado: "${teacher_context.trim()}".`,
    };
  }

  return { findings, processedEvidence, warnings };
}

function buildMockPdfBlob(worksheet, assessment, student) {
  const safeText = (str) =>
    String(str || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[()\\]/g, " ");

  const lines = [
    "LectorIA - Ficha Pedagogica de Practica",
    `Estudiante: ${safeText(student?.display_name || "Estudiante de prueba")}`,
    `Grado: ${safeText(student?.grade_level || "Primaria")}`,
    `Fecha: ${safeText(worksheet.created_at)}`,
    `Objetivo: ${safeText(worksheet.plan?.objective || "")}`,
    `Instrucciones: ${safeText(worksheet.plan?.instructions || "Sin instrucciones adicionales")}`,
    "------------------------------------------------------------",
    "Hallazgos confirmados por el docente:",
    ...(assessment?.findings || []).map(
      (f, i) =>
        `${i + 1}. [${safeText(f.category)}] ${safeText(f.observation).slice(0, 90)}`,
    ),
    "------------------------------------------------------------",
    "Espacio para practica guiada en aula:",
    ...(worksheet.plan?.exercises || []).map(
      (ex, i) => `Ejercicio ${i + 1}: ${safeText(ex.prompt).slice(0, 85)}`,
    ),
  ];

  const streamContent = [
    "BT",
    "/F1 11 Tf",
    "50 760 Td",
    "16 TL",
    ...lines.map((line, idx) =>
      idx === 0 ? `(${line}) Tj` : `T* (${line}) Tj`,
    ),
    "ET",
  ].join("\n");

  const objects = [
    "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
    "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
    "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
    `4 0 obj\n<< /Length ${streamContent.length} >>\nstream\n${streamContent}\nendstream\nendobj\n`,
    "5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
  ];

  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  for (const obj of objects) {
    offsets.push(pdf.length);
    pdf += obj;
  }
  const xrefStart = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objects.length; i++) {
    pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`;

  return new Blob([pdf], { type: "application/pdf" });
}

// ---------------------------------------------------------------------------
// Funciones del contrato API (/api/v1)
// ---------------------------------------------------------------------------

export async function checkHealth() {
  if (USE_MOCK) {
    await simulateDelay(150);
    return { status: "ok" };
  }
  const { data } = await apiClient.get("/health");
  return data;
}

const STUDENTS_STORAGE_KEY = "lectoria_students";
const ASSESSMENTS_STORAGE_KEY = "lectoria_assessments";
const WORKSHEETS_STORAGE_KEY = "lectoria_worksheets";

function readStorageList(key) {
  if (typeof window === "undefined" || !window.localStorage) return [];
  try {
    const raw = window.localStorage.getItem(key);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeStorageList(key, items) {
  if (typeof window === "undefined" || !window.localStorage) return;
  try {
    window.localStorage.setItem(key, JSON.stringify(items));
  } catch {
    // Ignorar errores de cuota de almacenamiento
  }
}

function upsertStorageItem(key, item) {
  if (!item?.id) return;
  const current = readStorageList(key);
  const next = [item, ...current.filter((existing) => existing.id !== item.id)];
  writeStorageList(key, next);
}

export async function listStudents() {
  if (USE_MOCK) {
    await simulateDelay(150);
    return [...mockDb.students];
  }
  const stored = readStorageList(STUDENTS_STORAGE_KEY);
  const seeded = mockDb.students[0];
  const others = stored.filter((s) => s.id !== INITIAL_STUDENT_ID);
  const next = [seeded, ...others];
  if (stored.length !== next.length || stored[0]?.id !== INITIAL_STUDENT_ID) {
    writeStorageList(STUDENTS_STORAGE_KEY, next);
  }
  return next;
}

export async function listStudentsMock() {
  return listStudents();
}

export async function createStudent(payload) {
  if (!payload?.display_name?.trim() || !payload?.grade_level?.trim()) {
    throw createApiError(
      "validation_error",
      "display_name y grade_level son obligatorios.",
    );
  }

  const student = {
    id: generateUuid(),
    display_name: payload.display_name.trim(),
    grade_level: payload.grade_level.trim(),
    notes: payload.notes?.trim() || null,
    created_at: nowIsoUtc(),
  };

  if (USE_MOCK) {
    await simulateDelay(250);
    mockDb.students.unshift(student);
    return student;
  }

  // El backend aún no expone POST /api/v1/students; persistimos localmente.
  const current = readStorageList(STUDENTS_STORAGE_KEY);
  writeStorageList(STUDENTS_STORAGE_KEY, [student, ...current]);
  return student;
}

export async function getStudent(studentId) {
  if (USE_MOCK) {
    await simulateDelay(150);
    const found = mockDb.students.find((s) => s.id === studentId);
    if (!found) {
      throw createApiError("http_error", "Estudiante no encontrado.");
    }
    return found;
  }

  const found = readStorageList(STUDENTS_STORAGE_KEY).find(
    (s) => s.id === studentId,
  );
  if (!found) {
    throw createApiError("http_error", "Estudiante no encontrado.");
  }
  return found;
}

/**
 * POST /api/v1/assessments (multipart/form-data)
 * Campos FormData exactos según backend/src/lectoria/api/assessments.py:
 *   student_id, text?, teacher_context?, task_instructions?, files?
 */
export async function createAssessment({
  student_id,
  text,
  teacher_context,
  task_instructions,
  files = [],
}) {
  if (USE_MOCK) {
    await simulateDelay(500);
    if (!student_id || (!text?.trim() && (!files || files.length === 0))) {
      throw createApiError(
        "validation_error",
        "At least one evidence item is required",
      );
    }

    const { findings, processedEvidence, warnings } = buildMockAssessmentData({
      text,
      files,
      teacher_context,
      task_instructions,
    });

    const assessment = {
      id: generateUuid(),
      student_id,
      status: "awaiting_confirmation",
      findings,
      evidence: processedEvidence,
      warnings,
      task_instructions: task_instructions || null,
      requires_teacher_review: true,
      created_at: nowIsoUtc(),
    };

    mockDb.assessments.unshift(assessment);
    return assessment;
  }

  const formData = new FormData();
  formData.append("student_id", student_id);
  if (text && text.trim()) {
    formData.append("text", text);
  }
  if (teacher_context && teacher_context.trim()) {
    formData.append("teacher_context", teacher_context);
  }
  if (task_instructions && task_instructions.trim()) {
    formData.append("task_instructions", task_instructions);
  }
  for (const item of files || []) {
    const fileObj = item instanceof File ? item : item.file;
    if (fileObj) {
      formData.append("files", fileObj);
    }
  }

  const { data } = await apiClient.post("/assessments", formData, {
    timeout: 90000,
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });
  upsertStorageItem(ASSESSMENTS_STORAGE_KEY, data);
  return data;
}

export async function getAssessment(assessmentId) {
  if (USE_MOCK) {
    await simulateDelay(150);
    const found = mockDb.assessments.find((a) => a.id === assessmentId);
    if (!found) {
      throw createApiError("http_error", "Assessment not found");
    }
    return found;
  }
  const { data } = await apiClient.get(`/assessments/${assessmentId}`);
  return data;
}

/**
 * POST /api/v1/assessments/{assessment_id}/confirm
 * Body exacto según AssessmentConfirm en domain/schemas.py:
 *   { decisions: [{ index, action: "approve"|"correct"|"discard", corrected_observation?, corrected_category? }], teacher_notes? }
 */
export async function confirmAssessment(assessmentId, payload) {
  if (USE_MOCK) {
    await simulateDelay(300);
    const idx = mockDb.assessments.findIndex((a) => a.id === assessmentId);
    if (idx === -1) {
      throw createApiError("http_error", "Assessment not found");
    }

    const current = mockDb.assessments[idx];
    const decisions = Array.isArray(payload?.decisions)
      ? payload.decisions
      : [];

    const approvedFindings = [];
    for (const decision of decisions) {
      const original = current.findings[decision.index];
      if (!original || decision.action === "discard") continue;
      if (decision.action === "correct") {
        approvedFindings.push({
          ...original,
          observation: decision.corrected_observation || original.observation,
          category: decision.corrected_category || original.category,
        });
      } else {
        approvedFindings.push(original);
      }
    }

    const updated = {
      ...current,
      status: "confirmed",
      findings: approvedFindings,
      teacher_notes: payload?.teacher_notes || null,
    };
    mockDb.assessments[idx] = updated;
    return updated;
  }

  const { data } = await apiClient.post(
    `/assessments/${assessmentId}/confirm`,
    payload,
  );
  upsertStorageItem(ASSESSMENTS_STORAGE_KEY, data);
  return data;
}

/**
 * POST /api/v1/assessments/{assessment_id}/worksheet
 * Devuelve WorksheetRead { id, assessment_id, status, created_at, plan }
 */
export async function generateWorksheet(assessmentId, payload) {
  if (USE_MOCK) {
    await simulateDelay(450);
    const assessment = mockDb.assessments.find((a) => a.id === assessmentId);
    if (!assessment) {
      throw createApiError("http_error", "Assessment not found");
    }
    if (assessment.status !== "confirmed") {
      throw createApiError(
        "validation_error",
        "La evaluación debe estar confirmada antes de generar la ficha PDF.",
      );
    }

    const instructions =
      payload?.instructions?.trim() || "Incluir espacio para observaciones";

    const worksheet = {
      id: generateUuid(),
      assessment_id: assessmentId,
      status: "ready",
      created_at: nowIsoUtc(),
      plan: {
        objective: "Fortalecer los aspectos observados en la sesión reciente.",
        instructions,
        exercises: [
          {
            prompt:
              "Lee en voz alta las palabras clave seleccionadas y subraya las sílabas complejas.",
            response_lines: 4,
            expected_answer: null,
            source_ids: ["REF-FLUIDEZ-03"],
          },
          {
            prompt:
              "Redacta dos oraciones breves cuidando la segmentación entre palabras.",
            response_lines: 5,
            expected_answer: null,
            source_ids: ["REF-ESCRITURA-02"],
          },
        ],
        source_ids: ["REF-FLUIDEZ-03", "REF-ESCRITURA-02"],
      },
    };

    mockDb.worksheets.unshift(worksheet);
    return worksheet;
  }

  const { data } = await apiClient.post(
    `/assessments/${assessmentId}/worksheet`,
    payload || undefined,
    {
      timeout: 130000,
    },
  );
  upsertStorageItem(WORKSHEETS_STORAGE_KEY, data);
  return data;
}

export async function downloadWorksheetPdf(worksheetId) {
  if (USE_MOCK) {
    await simulateDelay(250);
    const worksheet = mockDb.worksheets.find((w) => w.id === worksheetId);
    if (!worksheet) {
      throw createApiError("http_error", "Worksheet not found");
    }
    if (worksheet.status !== "ready") {
      throw createApiError(
        "validation_error",
        "La ficha aún está pendiente y no está lista para descarga.",
      );
    }
    const assessment = mockDb.assessments.find(
      (a) => a.id === worksheet.assessment_id,
    );
    const student = mockDb.students.find(
      (s) => s.id === assessment?.student_id,
    );
    return buildMockPdfBlob(worksheet, assessment, student);
  }

  const { data } = await apiClient.get(`/worksheets/${worksheetId}/download`, {
    responseType: "blob",
    timeout: 30000,
  });
  return data;
}

export async function submitCompletedWorksheet(
  worksheetId,
  { file, teacher_observations },
) {
  if (USE_MOCK) {
    await simulateDelay(400);
    const worksheet = mockDb.worksheets.find((w) => w.id === worksheetId);
    if (!worksheet) {
      throw createApiError("http_error", "Worksheet not found");
    }

    const submissionId = generateUuid();
    const submission = {
      id: submissionId,
      worksheet_id: worksheetId,
      status: "received",
      file_name: file?.name || "ficha_completada.pdf",
      media_type: file?.type || "application/pdf",
      teacher_observations: teacher_observations || null,
      created_at: nowIsoUtc(),
    };
    mockDb.submissions.unshift(submission);

    const parentAssessment = mockDb.assessments.find(
      (a) => a.id === worksheet.assessment_id,
    );
    if (parentAssessment) {
      const followUpAssessment = {
        id: generateUuid(),
        student_id: parentAssessment.student_id,
        status: "awaiting_confirmation",
        findings: [
          {
            category: "Informe comparativo tras ficha",
            observation: `Ficha "${submission.file_name}" analizada frente a la sesión previa: se observa mayor estabilidad en la segmentación y decodificación de sílabas trabadas.`,
            evidence_ids: [submissionId],
            supporting_excerpt: `Reingesta: ${submission.file_name}`,
            comparison_to_reference: true,
            reference_excerpt:
              parentAssessment.findings?.[0]?.observation || null,
            source_refs: ["REF-SEGUIMIENTO-01"],
          },
        ],
        evidence: [],
        warnings: [],
        task_instructions: null,
        requires_teacher_review: true,
        created_at: nowIsoUtc(),
      };
      mockDb.assessments.unshift(followUpAssessment);
    }

    return submission;
  }

  const formData = new FormData();
  if (file) {
    formData.append("file", file);
  }
  if (teacher_observations) {
    formData.append("teacher_observations", teacher_observations);
  }

  const { data } = await apiClient.post(
    `/worksheets/${worksheetId}/submissions`,
    formData,
    {
      timeout: 90000,
      headers: {
        "Content-Type": "multipart/form-data",
      },
    },
  );
  return data;
}

export async function getStudentHistory(studentId) {
  if (USE_MOCK) {
    await simulateDelay(250);
    const studentAssessments = mockDb.assessments.filter(
      (a) => a.student_id === studentId,
    );
    const assessmentIds = new Set(studentAssessments.map((a) => a.id));
    const studentWorksheets = mockDb.worksheets.filter((w) =>
      assessmentIds.has(w.assessment_id),
    );

    return {
      student_id: studentId,
      assessments: studentAssessments,
      worksheets: studentWorksheets,
    };
  }

  // El backend aún no expone GET /api/v1/students/{id}/history; leemos caché local.
  const studentAssessments = readStorageList(ASSESSMENTS_STORAGE_KEY).filter(
    (a) => a.student_id === studentId,
  );
  const assessmentIds = new Set(studentAssessments.map((a) => a.id));
  const studentWorksheets = readStorageList(WORKSHEETS_STORAGE_KEY).filter(
    (w) => assessmentIds.has(w.assessment_id),
  );

  return {
    student_id: studentId,
    assessments: studentAssessments,
    worksheets: studentWorksheets,
  };
}
