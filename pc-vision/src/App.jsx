import { useState, useEffect } from "react";
import { processImage } from "./api/visionApi";
import CurveEditor from "./components/CurveEditor";
import SplineCurveEditor from "./components/SplineCurveEditor"; 

export default function App() {
  const [file, setFile] = useState(null);
  const [images, setImages] = useState({ original: "", processed: "" });
  const [loadingMethod, setLoadingMethod] = useState(null);
  const [activeMethod, setActiveMethod] = useState(null);
  const [status, setStatus] = useState({});
  const [srcColor, setSrcColor] = useState("#000000");
  const [dstColor, setDstColor] = useState("#000000");
  const [showGammaUI, setShowGammaUI] = useState(false);
  const [showCurveUI, setShowCurveUI] = useState(false);
  const [gammaValue, setGammaValue] = useState(1.0);
  const [debounceGamma, setDebounceGamma] = useState(null);
  const [curvePoints, setCurvePoints] = useState([
    [0, 0],
    [255, 255],
  ]);
  const [expandedGroup, setExpandedGroup] = useState(null);
  const [message, setMessage] = useState("");
  const [aspectRatio, setAspectRatio] = useState(1); // для авторазмера
  const [comment, setComment] = useState("");
  const [curvePointsHistory, setCurvePointsHistory] = useState([]);
  const [splinePoints, setSplinePoints] = useState([
    [0, 0],
    [255, 255],
  ]);
  const [splinePointsHistory, setSplinePointsHistory] = useState([]);

  const showMessage = (text, duration = 2000) => {
    setMessage(text);
    setTimeout(() => setMessage(""), duration);
  };

  const handleUpload = (e) => {
    const selected = e.target.files[0];
    if (!selected) return;
    setFile(selected);
    const url = URL.createObjectURL(selected);
    setImages({ original: url, processed: "" });
    resetUI();
    showMessage("📸 Изображение загружено!");
    // получаем пропорции
    const img = new Image();
    img.onload = () => setAspectRatio(img.width / img.height);
    img.src = url;
  };

  const resetUI = () => {
    setActiveMethod(null);
    setShowCurveUI(false);
    setShowGammaUI(false);
    setImages((p) => ({ ...p, processed: "" }));
    setComment("");
  };

  const resetAllMethodUI = () => {
    setActiveMethod(null);
    setShowGammaUI(false);
    setShowCurveUI(false);
    setComment("");
    setImages((p) => ({ ...p, processed: "" }));
    setGammaValue(1.0);
    setCurvePoints([
      [0, 0],
      [255, 255],
    ]);
    setCurvePointsHistory([]);
    setSrcColor("#000000");
    setDstColor("#000000");
  };

  const handleProcess = async (method, extra = {}, auto = false) => {
    if (!file) return alert("Выберите изображение!");
    if (!auto && activeMethod === method && method !== "color_correction") {
      resetUI();
      return;
    }

    setLoadingMethod(method);
    if (!auto) setActiveMethod(method);
    setStatus({ [method]: "loading" });
    showMessage("🔄 Выполняется...");

    try {
      let result;
      if (method === "color_correction") {
        result = await processImage(file, method, {}, hexToRgb(srcColor), hexToRgb(dstColor));
      } else {
        result = await processImage(file, method, extra);
      }

      if (result?.processed) {
        setImages((p) => ({ ...p, processed: result.processed }));
        setStatus({ [method]: "success" });
        showMessage("✅ Готово!");
      } else {
        setStatus({ [method]: "error" });
        showMessage("❌ Ошибка при обработке!");
      }
    } catch {
      setStatus({ [method]: "error" });
      showMessage("⚠️ Не удалось применить метод!");
    } finally {
      setLoadingMethod(null);
    }
  };

  const handleDownload = () => {
    if (!images.processed || !file) return;
    const link = document.createElement("a");
    link.href = images.processed;
    const ext = file.name.split(".").pop();
    const base = file.name.replace(`.${ext}`, "");
    link.download = `${base}_processed.${ext}`;
    link.click();
    showMessage("💾 Файл сохранён!");
  };

  const hexToRgb = (hex) => {
    const b = parseInt(hex.replace("#", ""), 16);
    return [(b >> 16) & 255, (b >> 8) & 255, b & 255];
  };

  const handlePickColor = (e) => {
    if (activeMethod !== "color_correction") return;
    const img = e.target;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    ctx.drawImage(img, 0, 0);
    const rect = img.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * img.naturalWidth;
    const y = ((e.clientY - rect.top) / rect.height) * img.naturalHeight;
    const pixel = ctx.getImageData(x, y, 1, 1).data;
    const hex =
      "#" + [pixel[0], pixel[1], pixel[2]].map((x) => x.toString(16).padStart(2, "0")).join("");
    setSrcColor(hex);
    showMessage(`🎯 Исходный цвет выбран: ${hex}`);
  };

  // автоматическое применение цветокоррекции
  useEffect(() => {
    if (activeMethod === "color_correction") {
      const timeout = setTimeout(() => {
        if (srcColor !== "#000000" && dstColor !== "#000000") {
          handleProcess("color_correction", true);
        }
      }, 120);
      return () => clearTimeout(timeout);
    }
  }, [dstColor, srcColor, activeMethod]);

  const groups = [
    {
      title: "Отражения",
      methods: [{ key: "flip_horizontal", label: "Отразить по горизонтали" }],
    },
    {
      title: "Градации серого",
      methods: [
        { key: "grayscale_weighted", label: "Полутоновое (взвешенное)" },
        { key: "grayscale_average", label: "Полутоновое (среднее)" },
      ],
    },
    {
      title: "Контраст",
      methods: [
        { key: "linear_contrast", label: "Линейная коррекция" },
        {
          key: "gamma_correction",
          label: "Гамма-коррекция",
          onClick: () => {
            resetUI();
            setShowCurveUI(false);
            setShowGammaUI(true);
            setActiveMethod("gamma_correction");
            setComment(
              "При γ < 1 изображение становится светлее. При γ > 1 — темнее."
            );
          },
        },
        {
          key: "brightness_piecewise",
          label: "Кусочно-линейная коррекция",
          onClick: () => {
            resetUI();
            setShowGammaUI(false);
            setShowCurveUI(true);
            setActiveMethod("brightness_piecewise");
            setComment("Перетаскивай точки на графике. Изображение обновляется сразу.");
          },
        },
        {
          key: "brightness_spline",
          label: "Кубический сплайн",
          onClick: () => {
            resetAllMethodUI(); // сброс всех старых UI и данных
            setShowCurveUI(true);
            setActiveMethod("brightness_spline");
            setComment("Перетаскивай точки на графике. Изображение обновляется сразу (сплайн).");
          },
        },
      ],
    },
    {
      title: "Цветокоррекция",
      methods: [
        { key: "gray_world", label: "Серый мир" },
        {
          key: "color_correction",
          label: "Коррекция с опорным цветом",
          onClick: () => {
            resetUI();
            setActiveMethod("color_correction");
            setComment("💡 Кликни на оригинальном изображении, чтобы выбрать исходный цвет.");
          },
        },
      ],
    },
  ];

  // адаптивные размеры изображений
  const getImageStyle = () => {
    if (aspectRatio > 1.3)
      return { width: "90%", height: "auto", maxHeight: "82vh" }; // горизонтальное
    if (aspectRatio < 0.8)
      return { height: "80vh", width: "auto", maxWidth: "45vw" }; // вертикальное
    return { width: "80%", height: "auto", maxHeight: "82vh" }; // квадратное
  };

  return (
    <div
      style={{
        display: "flex",
        height: "100vh",
        width: "100vw",
        background: "linear-gradient(135deg,#0f2027,#203a43,#2c5364)",
        color: "#fff",
        fontFamily: "Segoe UI, sans-serif",
        overflow: "hidden",
      }}
    >
      {/* Левая панель */}
      <div
        style={{
          flexShrink: 0,
          width: "340px",
          background: "rgba(255,255,255,0.08)",
          backdropFilter: "blur(6px)",
          padding: "1rem",
          display: "flex",
          flexDirection: "column",
          gap: "1rem",
          overflowY: "auto",
        }}
      >
        <h1 style={{ fontSize: "1.8rem", textAlign: "center", color: "#fffc00" }}>PC-Vision</h1>

        {/* Загрузка */}
        <label
          htmlFor="file-upload"
          style={{
            display: "block",
            padding: "10px 15px",
            backgroundColor: "#4f46e5",
            borderRadius: "10px",
            textAlign: "center",
            cursor: "pointer",
            fontWeight: "bold",
          }}
        >
          {file ? file.name : "📁 Загрузить"}
        </label>
        <input
          id="file-upload"
          type="file"
          accept="image/*"
          onChange={handleUpload}
          style={{ display: "none" }}
        />

        {/* Скачивание */}
        {images.processed && (
          <button
            onClick={handleDownload}
            style={{
              padding: "10px",
              backgroundColor: "#22c55e",
              borderRadius: "10px",
              border: "none",
              fontWeight: "bold",
              cursor: "pointer",
            }}
          >
            💾 Скачать
          </button>
        )}

        {/* Кнопки методов */}
        {file && (
          <div style={{ display: "flex", flexDirection: "column", gap: "0.7rem" }}>
            {groups.map((group, gi) => (
              <div
                key={gi}
                style={{
                  background: expandedGroup === gi ? "rgba(99,102,241,0.4)" : "rgba(255,255,255,0.05)",
                  borderRadius: "12px",
                  padding: "0.5rem",
                }}
              >
                <div
                  onClick={() => setExpandedGroup(expandedGroup === gi ? null : gi)}
                  style={{
                    cursor: "pointer",
                    fontWeight: "bold",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                  }}
                >
                  <span>{group.title}</span>
                  <span>{expandedGroup === gi ? "▲" : "▼"}</span>
                </div>

                {expandedGroup === gi && (
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem", marginTop: "0.4rem" }}>
                    {group.methods.map((m) => (
                      <button
                        key={m.key}
                        onClick={() => {
                          // Обнуляем предыдущие данные и комментарии
                          setImages((p) => ({ ...p, processed: "" }));
                          setActiveMethod(null);
                          setShowCurveUI(false);
                          setShowGammaUI(false);
                          setComment("");

                          resetAllMethodUI(); // Полный сброс всех UI
                          if (m.onClick) m.onClick();
                          else handleProcess(m.key);
                        }}
                        disabled={loadingMethod && loadingMethod !== m.key}
                        style={{
                          flex: "1 1 45%",
                          backgroundColor: activeMethod === m.key ? "#16a34a" : "#6366f1",
                          border: "none",
                          borderRadius: "8px",
                          padding: "8px",
                          color: "#fff",
                          fontWeight: "bold",
                          cursor: "pointer",
                          transition: "all 0.2s ease",
                        }}
                      >
                        {m.label}
                        {status[m.key] === "success" && " ✅"}
                        {status[m.key] === "error" && " ❌"}
                        {status[m.key] === "loading" && " ⏳"}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Комментарии к выбранным методам — ниже таблицы */}
        {comment && (
          <p
            style={{
              background: "rgba(255,255,255,0.1)",
              padding: "10px",
              borderRadius: "10px",
              fontSize: "0.9rem",
              color: "#e5e7eb",
              textAlign: "center",
              lineHeight: "1.4",
              marginTop: "0.5rem",
            }}
          >
            {comment}
          </p>
        )}

        {/* UI блоки для гамма/кривая/цвета */}
        {showGammaUI && (
          <div className="flex flex-col items-center gap-2 mt-2 p-2 bg-gray-900 rounded-2xl shadow-lg">
            <h3 className="text-xl font-bold text-white">Гамма-коррекция</h3>
            <p className="text-gray-300 text-sm text-center max-w-xs">
              При <b>γ &lt; 1</b> — изображение становится <b>светлее</b>.<br />
              При <b>γ &gt; 1</b> — изображение становится <b>темнее</b>.
            </p>
            <input
              type="range"
              min="0.1"
              max="3"
              step="0.1"
              value={gammaValue}
              onChange={(e) => {
                const val = parseFloat(e.target.value);
                setGammaValue(val);
                if (debounceGamma) clearTimeout(debounceGamma);
                const t = setTimeout(() => handleProcess("gamma_correction", { gamma: val }, true), 300);
                setDebounceGamma(t);
              }}
              className="w-full accent-green-500"
            />
            <span className="text-white text-sm">γ = {gammaValue.toFixed(1)}</span>
          </div>
        )}

        {showCurveUI && (
        <div
          style={{
            background: "#1f2937",
            padding: "10px",
            borderRadius: "12px",
            boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            marginTop: "0.5rem",
          }}
        >
          <h3 style={{ color: "#fff", fontSize: "1.1rem", marginBottom: "4px" }}>Кусочно-линейная коррекция</h3>
          <p style={{ color: "#d1d5db", fontSize: "0.8rem", marginBottom: "8px", textAlign: "center" }}>
            Перетаскивай точки на графике.<br />Изображение обновляется сразу.
          </p>

          <CurveEditor
            width={300}
            height={300}
            points={curvePoints}
            onChange={(p) => {
              setCurvePointsHistory((prev) => [...prev, curvePoints]); // сохраняем старую точку
              setCurvePoints(p);
              handleProcess("brightness_piecewise", { points: p }, true);
            }}
          />

          {/* Кнопки управления точками */}
          <div style={{ display: "flex", gap: "0.5rem", marginTop: "8px" }}>
            {/* Добавить точку */}
            <button
              onClick={() => {
                const newPoints = [...curvePoints, [128, 128]].sort((a, b) => a[0] - b[0]);
                setCurvePoints(newPoints);
                handleProcess("brightness_piecewise", { points: newPoints }, true);
              }}
              style={{
                backgroundColor: "#4f46e5",
                color: "#fff",
                border: "none",
                borderRadius: "6px",
                padding: "6px 10px",
                cursor: "pointer",
              }}
            >
              ➕ Точка
            </button>

            {/* Удалить последнюю точку (кроме крайних) */}
            <button
              onClick={() => {
                if (curvePoints.length > 2) {
                  const newPoints = curvePoints.slice(0, -1);
                  setCurvePoints(newPoints);
                  handleProcess("brightness_piecewise", { points: newPoints }, true);
                }
              }}
              style={{
                backgroundColor: "#ef4444",
                color: "#fff",
                border: "none",
                borderRadius: "6px",
                padding: "6px 10px",
                cursor: curvePoints.length > 2 ? "pointer" : "not-allowed",
              }}
              disabled={curvePoints.length <= 2}
            >
              ➖ Точка
            </button>

            {/* Откат последнего изменения */}
            <button
              onClick={() => {
                if (curvePointsHistory.length > 0) {
                  const prev = curvePointsHistory[curvePointsHistory.length - 1];
                  setCurvePoints(prev);
                  setCurvePointsHistory(curvePointsHistory.slice(0, -1));
                  handleProcess("brightness_piecewise", { points: prev }, true);
                }
              }}
              style={{
                backgroundColor: "#f59e0b",
                color: "#fff",
                border: "none",
                borderRadius: "6px",
                padding: "6px 10px",
                cursor: curvePointsHistory.length > 0 ? "pointer" : "not-allowed",
              }}
              disabled={curvePointsHistory.length === 0}
            >
              ⏪ Откат
            </button>

            {/* Сброс всех точек */}
            <button
              onClick={() => {
                const defaultPoints = [
                  [0, 0],
                  [255, 255],
                ];
                setCurvePoints(defaultPoints);
                setCurvePointsHistory([]);
                setImages((p) => ({ ...p, processed: "" })); // сброс обработанного
              }}
              style={{
                backgroundColor: "#10b981",
                color: "#fff",
                border: "none",
                borderRadius: "6px",
                padding: "6px 10px",
                cursor: "pointer",
              }}
            >
              🔄 Сброс
            </button>
          </div>
        </div>
      )}

      {activeMethod === "brightness_spline" && (
        <div style={{
          background: "#1f2937",
          padding: "10px",
          borderRadius: "12px",
          boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          marginTop: "0.5rem",
        }}>
          <h3 style={{ color: "#fff", fontSize: "1.1rem", marginBottom: "4px" }}>
            Коррекция яркости (сплайн)
          </h3>
          <p style={{ color: "#d1d5db", fontSize: "0.8rem", marginBottom: "8px", textAlign: "center" }}>
            Перетаскивай точки на графике.<br />Изображение обновляется сразу (сплайн).
          </p>

          <SplineCurveEditor
            width={300}
            height={300}
            points={splinePoints}
            onChange={(p) => {
              setSplinePointsHistory((prev) => [...prev, splinePoints]);
              setSplinePoints(p);
              handleProcess("brightness_spline", { points: p }, true);
            }}
          />

          <div style={{ display: "flex", gap: "0.5rem", marginTop: "8px" }}>
            <button onClick={() => {
              const newPoints = [...splinePoints, [128,128]].sort((a,b)=>a[0]-b[0]);
              setSplinePoints(newPoints);
              handleProcess("brightness_spline", { points: newPoints }, true);
            }}>➕ Точка</button>

            <button onClick={() => {
              if(splinePoints.length>2){
                const newPoints = splinePoints.slice(0,-1);
                setSplinePoints(newPoints);
                handleProcess("brightness_spline", { points: newPoints }, true);
              }
            }}>➖ Точка</button>

            <button onClick={() => {
              if(splinePointsHistory.length>0){
                const prev = splinePointsHistory[splinePointsHistory.length-1];
                setSplinePoints(prev);
                setSplinePointsHistory(splinePointsHistory.slice(0,-1));
                handleProcess("brightness_spline", { points: prev }, true);
              }
            }}>⏪ Откат</button>

            <button onClick={() => {
              const defaultPoints = [[0,0],[255,255]];
              setSplinePoints(defaultPoints);
              setSplinePointsHistory([]);
              setImages(p=>({...p, processed:""}));
            }}>🔄 Сброс</button>
          </div>
        </div>
      )}

      {activeMethod === "color_correction" && (
        <div style={{ display: "flex", gap: "0.8rem", marginTop: "0.5rem", alignItems: "center", justifyContent: "center" }}>
          <div style={{ textAlign: "center" }}>
            <label>Исходный цвет</label>
            <input
              type="color"                
              value={srcColor}
              onChange={(e) => setSrcColor(e.target.value)}
              style={{ width: "35px", height: "35px", borderRadius: "50%", border: "none", cursor: "pointer" }}
            />
          </div>
          <div style={{ textAlign: "center" }}>
            <label>Целевой цвет</label>
            <input                
              type="color"
              value={dstColor}
              onChange={(e) => setDstColor(e.target.value)}
              style={{ width: "35px", height: "35px", borderRadius: "50%", border: "none", cursor: "pointer" }}
            />
          </div>
        </div>
      )}

      </div>

      {/* Правая часть */}
      <div
        style={{
          width: "calc(100vw - 340px)",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          gap: "2rem",
          position: "relative",
        }}
      >
        {message && (
          <div
            style={{
              position: "absolute",
              top: "15px",
              background: "rgba(0,0,0,0.6)",
              padding: "10px 20px",
              borderRadius: "10px",
              fontWeight: "bold",
              animation: "fadeIn 0.3s ease",
            }}
          >
            {message}
          </div>
        )}

        {images.original && (
          <div style={{ textAlign: "center" }}>
            <h3>Оригинал</h3>
            <img
              src={images.original}
              alt="original"
              onClick={handlePickColor}
              style={{
                ...getImageStyle(),
                borderRadius: "12px",
                boxShadow: "0 8px 24px rgba(0,0,0,0.5)",
                cursor: activeMethod === "color_correction" ? "crosshair" : "default",
              }}
            />
          </div>
        )}

        {images.processed && (
          <div style={{ textAlign: "center" }}>
            <h3>Обработанное</h3>
            <img
              src={images.processed}
              alt="processed"
              style={{
                ...getImageStyle(),
                borderRadius: "12px",
                boxShadow: "0 8px 24px rgba(0,0,0,0.5)",
              }}
            />
          </div>
        )}
      </div>
    </div>
  );
}
