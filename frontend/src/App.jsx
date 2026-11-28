import { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  FileText,
  GitCompare,
  HelpCircle,
  Moon,
  Sun,
  Users,
  X,
} from "lucide-react";
import {
  USE_MOCK,
  checkHealth,
  confirmAssessment,
  createAssessment,
  createStudent,
  downloadWorksheetPdf,
  generateWorksheet,
  getStudentHistory,
  listStudents,
  submitCompletedWorksheet,
} from "./services/api";
import StudentSelector from "./components/StudentSelector";
import StudentModal from "./components/StudentModal";
import StudentsDirectory from "./components/StudentsDirectory";
import MultimodalUpload from "./components/MultimodalUpload";
import ValidationPanel from "./components/ValidationPanel";
import WorksheetPanel from "./components/WorksheetPanel";
import ReingestPanel from "./components/ReingestPanel";
import HelpModal from "./components/HelpModal";
import { useAnalysisProgress } from "./hooks/useAnalysisProgress";

const NAV_ITEMS = [
  { id: "notebook", label: "Cuaderno de Aula", icon: BookOpen },
  { id: "students", label: "Estudiantes", icon: Users },
  { id: "worksheets", label: "Fichas PDF", icon: FileText },
  { id: "reingest", label: "Seguimiento y Reingesta", icon: GitCompare },
];

export default function App() {
  const [darkMode, setDarkMode] = useState(() => {
    if (typeof window === "undefined") return false;
    return localStorage.getItem("lectoria-theme") === "dark";
  });
  const [activeNav, setActiveNav] = useState("notebook");
  const [showHelp, setShowHelp] = useState(false);
  const [showStudentModal, setShowStudentModal] = useState(false);

  const [healthStatus, setHealthStatus] = useState("checking");
  const [students, setStudents] = useState([]);
  const [selectedStudentId, setSelectedStudentId] = useState("");
  const [currentAssessment, setCurrentAssessment] = useState(null);
  const [historiesByStudent, setHistoriesByStudent] = useState({});
  const [toast, setToast] = useState("");

  const [isCreatingStudent, setIsCreatingStudent] = useState(false);
  const [isSubmittingAssessment, setIsSubmittingAssessment] = useState(false);
  const analysisStageIndex = useAnalysisProgress(isSubmittingAssessment);
  const [isConfirming, setIsConfirming] = useState(false);
  const [isGeneratingWorksheet, setIsGeneratingWorksheet] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [isSubmittingWorksheet, setIsSubmittingWorksheet] = useState(false);
  const [globalError, setGlobalError] = useState("");

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add("dark");
      localStorage.setItem("lectoria-theme", "dark");
    } else {
      root.classList.remove("dark");
      localStorage.setItem("lectoria-theme", "light");
    }
  }, [darkMode]);

  const showToast = useCallback((msg) => {
    setToast(msg);
    setTimeout(() => {
      setToast((prev) => (prev === msg ? "" : prev));
    }, 4000);
  }, []);

  const refreshHistory = useCallback(async (studentId) => {
    if (!studentId) return;
    try {
      const data = await getStudentHistory(studentId);
      setHistoriesByStudent((prev) => ({
        ...prev,
        [studentId]: data,
      }));
    } catch (err) {
      setGlobalError(
        err?.response?.data?.error?.message ||
          err.message ||
          "No se pudo cargar el historial del estudiante.",
      );
    }
  }, []);

  useEffect(() => {
    async function bootstrap() {
      try {
        const health = await checkHealth();
        setHealthStatus(health?.status === "ok" ? "ok" : "error");
      } catch {
        setHealthStatus("error");
      }

      const initialStudents = await listStudents();
      setStudents(initialStudents);
      if (initialStudents.length > 0) {
        setSelectedStudentId(initialStudents[0].id);
        await Promise.all(initialStudents.map((s) => refreshHistory(s.id)));
      }
    }
    bootstrap();
  }, [refreshHistory]);

  function handleSelectStudent(newStudentId) {
    setSelectedStudentId(newStudentId);
    setCurrentAssessment(null);
    setGlobalError("");
    refreshHistory(newStudentId);
  }

  async function handleCreateStudent(payload) {
    setIsCreatingStudent(true);
    setGlobalError("");
    try {
      const created = await createStudent(payload);
      setStudents((prev) => [created, ...prev]);
      handleSelectStudent(created.id);
      showToast(`Alumno "${created.display_name}" registrado.`);
    } finally {
      setIsCreatingStudent(false);
    }
  }

  async function handleSubmitAssessment(payload) {
    setIsSubmittingAssessment(true);
    setGlobalError("");
    try {
      const assessment = await createAssessment(payload);
      setCurrentAssessment(assessment);
      await refreshHistory(payload.student_id);
      showToast("Evidencias analizadas en la mesa de revisión.");
    } catch (err) {
      if (isTimeoutError(err)) {
        await refreshHistory(payload.student_id);
        setGlobalError(
          "El análisis tardó más de lo esperado. Verifica el historial del estudiante antes de reintentar.",
        );
      } else {
        setGlobalError(
          err?.response?.data?.error?.message ||
            err.message ||
            "No se pudieron procesar las evidencias.",
        );
      }
    } finally {
      setIsSubmittingAssessment(false);
    }
  }

  async function handleConfirmAssessment(assessmentId, payload) {
    setIsConfirming(true);
    setGlobalError("");
    try {
      const confirmed = await confirmAssessment(assessmentId, payload);
      setCurrentAssessment(confirmed);
      await refreshHistory(selectedStudentId);
      showToast("Hallazgos validados. Ya puedes generar la ficha PDF.");
    } catch (err) {
      setGlobalError(
        err?.response?.data?.error?.message ||
          err.message ||
          "No se pudo confirmar la evaluación.",
      );
    } finally {
      setIsConfirming(false);
    }
  }

  async function handleGenerateWorksheet(assessmentId, payload) {
    setIsGeneratingWorksheet(true);
    setGlobalError("");
    try {
      await generateWorksheet(assessmentId, payload);
      await refreshHistory(selectedStudentId);
      showToast("Ficha PDF generada y añadida al repositorio.");
    } catch (err) {
      if (isTimeoutError(err) && selectedStudentId) {
        try {
          const history = await getStudentHistory(selectedStudentId);
          setHistoriesByStudent((prev) => ({
            ...prev,
            [selectedStudentId]: history,
          }));
          const existing = history?.worksheets?.find(
            (w) => w.assessment_id === assessmentId,
          );
          if (existing?.status === "ready") {
            showToast("La ficha PDF ya quedó lista en el repositorio.");
            return;
          }
          if (existing?.status === "pending") {
            setGlobalError(
              "La ficha sigue generándose en el servidor. Espera unos segundos y consulta el historial antes de reintentar.",
            );
            return;
          }
        } catch {
          // Si la consulta de estado falla, mostramos el mensaje de timeout controlado.
        }
      }
      setGlobalError(
        err?.response?.data?.error?.message ||
          err.message ||
          "No se pudo generar la ficha PDF.",
      );
    } finally {
      setIsGeneratingWorksheet(false);
    }
  }

  async function handleDownloadWorksheet(worksheetId) {
    setIsDownloading(true);
    setGlobalError("");
    try {
      const blob = await downloadWorksheetPdf(worksheetId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `lectoria-ficha-${worksheetId.slice(0, 8)}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast("Descarga de ficha PDF iniciada.");
    } catch (err) {
      setGlobalError(
        err?.response?.data?.error?.message ||
          err.message ||
          "No se pudo descargar el PDF.",
      );
    } finally {
      setIsDownloading(false);
    }
  }

  async function handleSubmitCompletedWorksheet(worksheetId, payload) {
    setIsSubmittingWorksheet(true);
    setGlobalError("");
    try {
      const result = await submitCompletedWorksheet(worksheetId, payload);
      await refreshHistory(selectedStudentId);
      showToast("Ficha completada procesada en el seguimiento.");
      return result;
    } finally {
      setIsSubmittingWorksheet(false);
    }
  }

  const activeStudent = students.find((s) => s.id === selectedStudentId);
  const activeHistory = historiesByStudent[selectedStudentId] || {
    assessments: [],
    worksheets: [],
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF7F2] text-[#1C1917] transition-colors lg:flex-row dark:bg-[#171513] dark:text-[#FAF7F2]">
      {/* Sidebar lateral fijo a la izquierda (~210px) en Turquesa Académico (#0F6E73) */}
      <aside className="flex w-full shrink-0 flex-col justify-between bg-[#0F6E73] text-[#FAF7F2] lg:sticky lg:top-0 lg:h-screen lg:w-[210px]">
        <div>
          {/* Logo LectorIA */}
          <div className="flex items-center gap-2.5 border-b border-[#FAF7F2]/15 px-5 py-5">
            <BookOpen className="h-5 w-5 text-[#FAF7F2]" />
            <span className="font-serif text-xl font-bold tracking-tight">
              LectorIA
            </span>
          </div>

          {/* 4 opciones de navegación vertical */}
          <nav
            aria-label="Navegación principal"
            className="mt-3 space-y-1 px-2.5"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveNav(item.id)}
                  className={`flex w-full items-center gap-2.5 px-3 py-2.5 text-left text-xs font-medium transition-colors cursor-pointer ${
                    active
                      ? "bg-[#0A5256] text-[#FAF7F2]"
                      : "text-[#FAF7F2]/80 hover:bg-[#0A5256]/50 hover:text-[#FAF7F2]"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Pie discreto del sidebar: estado, ayuda y tema */}
        <div className="border-t border-[#FAF7F2]/15 px-4 py-4 text-[11px] text-[#FAF7F2]/75">
          <p className="mb-3">
            {healthStatus === "ok"
              ? USE_MOCK
                ? "● Modo simulación"
                : "● API conectada"
              : "○ Sin conexión"}
          </p>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setShowHelp(true)}
              aria-label="Abrir guía rápida"
              className="inline-flex items-center gap-1 hover:text-[#FAF7F2] cursor-pointer"
            >
              <HelpCircle className="h-3.5 w-3.5" />
              Guía
            </button>
            <button
              type="button"
              onClick={() => setDarkMode((prev) => !prev)}
              aria-label={
                darkMode ? "Activar modo claro" : "Activar modo oscuro"
              }
              className="inline-flex items-center gap-1 hover:text-[#FAF7F2] cursor-pointer"
            >
              {darkMode ? (
                <Sun className="h-3.5 w-3.5" />
              ) : (
                <Moon className="h-3.5 w-3.5" />
              )}
              {darkMode ? "Claro" : "Oscuro"}
            </button>
          </div>
        </div>
      </aside>

      {/* Área principal */}
      <main className="flex min-w-0 flex-1 flex-col bg-[#FAF7F2] dark:bg-[#171513]">
        {(toast || globalError) && (
          <div className="border-b border-[#E2DDD4] px-6 py-2.5 dark:border-[#2E2924]">
            {toast && (
              <div
                role="status"
                className="flex items-center justify-between gap-3 border-l-4 border-[#0F6E73] bg-[#EFECE6] px-4 py-2 text-xs font-medium text-[#1C1917] dark:bg-[#1E1B18] dark:text-[#FAF7F2]"
              >
                <span>{toast}</span>
                <button
                  type="button"
                  onClick={() => setToast("")}
                  aria-label="Cerrar aviso"
                  className="p-0.5 text-[#57534E] hover:text-[#1C1917] cursor-pointer"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}

            {globalError && (
              <div
                role="alert"
                className="flex items-center justify-between gap-3 border-l-4 border-[#C2410C] bg-[#FFEDD5] px-4 py-2 text-xs font-medium text-[#C2410C]"
              >
                <span>{globalError}</span>
                <button
                  type="button"
                  onClick={() => setGlobalError("")}
                  className="font-semibold underline cursor-pointer"
                >
                  Cerrar
                </button>
              </div>
            )}
          </div>
        )}

        {activeNav === "notebook" && (
          <div className="grid flex-1 lg:grid-cols-[40fr_60fr]">
            {/* Columna izquierda de Cuaderno de Aula (#EFECE6) */}
            <section className="flex flex-col border-b border-[#E2DDD4] bg-[#EFECE6] px-6 py-7 lg:border-r lg:border-b-0 lg:px-8 dark:border-[#2E2924] dark:bg-[#1E1B18]">
              <StudentSelector
                students={students}
                selectedStudentId={selectedStudentId}
                onSelectStudent={handleSelectStudent}
                onOpenNewStudentModal={() => setShowStudentModal(true)}
              />

              <MultimodalUpload
                selectedStudentId={selectedStudentId}
                onSubmitAssessment={handleSubmitAssessment}
                isSubmitting={isSubmittingAssessment}
                analysisStageIndex={analysisStageIndex}
              />
            </section>

            {/* Columna derecha de Cuaderno de Aula (#FAF7F2) */}
            <section className="bg-[#FAF7F2] px-6 py-7 lg:px-10 dark:bg-[#171513]">
              <ValidationPanel
                key={currentAssessment?.id || "empty"}
                assessment={currentAssessment}
                onConfirmAssessment={handleConfirmAssessment}
                onRecoverWithText={() => {
                  window.scrollTo({ top: 0, behavior: "smooth" });
                  showToast(
                    "Añade una transcripción manual en la pestaña Texto.",
                  );
                }}
                onGoToWorksheet={() => setActiveNav("worksheets")}
                isConfirming={isConfirming}
                isAnalyzing={isSubmittingAssessment}
                analysisStageIndex={analysisStageIndex}
              />
            </section>
          </div>
        )}

        {activeNav === "students" && (
          <StudentsDirectory
            students={students}
            historiesByStudent={historiesByStudent}
            selectedStudentId={selectedStudentId}
            onSelectAndGoToNotebook={(studentId) => {
              handleSelectStudent(studentId);
              setActiveNav("notebook");
            }}
            onOpenNewStudentModal={() => setShowStudentModal(true)}
          />
        )}

        {activeNav === "worksheets" && (
          <WorksheetPanel
            student={activeStudent}
            assessment={currentAssessment}
            worksheets={activeHistory.worksheets}
            assessments={activeHistory.assessments}
            onGenerateWorksheet={handleGenerateWorksheet}
            onDownloadWorksheet={handleDownloadWorksheet}
            isGenerating={isGeneratingWorksheet}
            isDownloading={isDownloading}
          />
        )}

        {activeNav === "reingest" && (
          <ReingestPanel
            student={activeStudent}
            history={activeHistory}
            onSelectAssessment={(item) => {
              setCurrentAssessment(item);
              setActiveNav("notebook");
            }}
            onSubmitCompletedWorksheet={handleSubmitCompletedWorksheet}
            isSubmittingWorksheet={isSubmittingWorksheet}
          />
        )}
      </main>

      <StudentModal
        isOpen={showStudentModal}
        onClose={() => setShowStudentModal(false)}
        onCreateStudent={handleCreateStudent}
        isCreating={isCreatingStudent}
      />

      <HelpModal isOpen={showHelp} onClose={() => setShowHelp(false)} />
    </div>
  );
}
