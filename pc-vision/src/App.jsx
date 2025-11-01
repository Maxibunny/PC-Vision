import { useState, useEffect } from "react";
import { processImage } from "./api/visionApi";
import CurveEditor from "./components/CurveEditor";

export default function App() {
  const [file, setFile] = useState(null);
  const [images, setImages] = useState({ original: "", processed: "" });
  const [loadingMethod, setLoadingMethod] = useState(null);
  const [activeMethod, setActiveMethod] = useState(null);
  const [status, setStatus] = useState({});
  const [method, setMethod] = useState(null);
  const [srcColor, setSrcColor] = useState("#000000");
  const [dstColor, setDstColor] = useState("#000000");
  const [fade, setFade] = useState(false);
  const [showGammaUI, setShowGammaUI] = useState(false);
  const [showCurveUI, setShowCurveUI] = useState(false);
  const [gammaValue, setGammaValue] = useState(1.0);
  const [debounceGamma, setDebounceGamma] = useState(null);
  const [curvePoints, setCurvePoints] = useState([
    [0, 0],
    [255, 255],
  ]);

  const handleUpload = (e) => {
    const selected = e.target.files[0];
    setFile(selected);
    if (selected) {
      setImages({ original: URL.createObjectURL(selected), processed: "" });
      setStatus({});
      setActiveMethod(null);
    }
  };

  const handleProcess = async (method, extra = {}, auto = false) => {
    if (!file) return alert("Выберите изображение!");

    // При повторном клике на метод (кроме color_correction) — переключаем off
    if (!auto && activeMethod === method && method !== "color_correction") {
      setActiveMethod(null);
      setStatus({});
      setImages((prev) => ({ ...prev, processed: "" }));
      return;
    }

    setLoadingMethod(method);
    if (!auto) setActiveMethod(method);
    setStatus({ [method]: "loading" });

    try {
      let result;

      if (method === "color_correction") {
        // если цвета не выбраны — показываем оригинал
        if (srcColor === "#000000" && dstColor === "#000000") {
          setFade(true);
          setTimeout(() => {
            setImages((prev) => ({ ...prev, processed: prev.original }));
            setFade(false);
          }, 200);
          setStatus({ [method]: "idle" });
          setLoadingMethod(null);
          return;
        }

        // для color_correction: Rsrc, Rdst передаются отдельными аргументами
        result = await processImage(file, method, {}, hexToRgb(srcColor), hexToRgb(dstColor));
      } else {
        // Для brightness_piecewise передаём массив точек (extra.points)
        // processImage сам сериализует массив в "x,y;x,y;..."
        result = await processImage(file, method, extra);
      }

      if (result && result.processed) {
        setImages((prev) => ({ ...prev, processed: result.processed }));
        setStatus({ [method]: "success" });
      } else {
        // на случай неожиданных ответов
        setStatus({ [method]: "error" });
        if (!auto) setActiveMethod(null);
      }
    } catch (error) {
      console.error("Ошибка:", error);
      setStatus({ [method]: "error" });
      if (!auto) setActiveMethod(null);
    } finally {
      setLoadingMethod(null);
    }
  };

  const handleDownload = () => {
    if (!images.processed || !file) return;
    const link = document.createElement("a");
    link.href = images.processed;
    const nameParts = file.name.split(".");
    const ext = nameParts.pop();
    const baseName = nameParts.join(".");
    link.download = `${baseName}_processed.${ext}`;
    link.click();
  };

  const methods = [
    { key: "flip_horizontal", label: "Отразить по горизонтали" },
    { key: "grayscale_weighted", label: "Полутоновое (взвешенное)" },
    { key: "grayscale_average", label: "Полутоновое (среднее)" },
    { key: "color_correction", label: "Коррекция с опорным цветом" },
    { key: "gray_world", label: "Серый мир" },
    { key: "linear_contrast", label: "Линейная коррекция контраста" },
    {
      key: "gamma_correction",
      label: "Гамма-коррекция",
      onClick: () => {
        // Закрываем кусочно-линейную и сбрасываем старое изображение
        setShowCurveUI(false);
        setShowGammaUI(true);
        setImages((prev) => ({ ...prev, processed: "" }));
        setActiveMethod("gamma_correction");
      },
    },
    {
      key: "brightness_piecewise",
      label: "Кусочно-линейная коррекция",
      onClick: () => {
        // Закрываем гамма UI и сбрасываем старое изображение
        setShowGammaUI(false);
        setShowCurveUI(true);
        setImages((prev) => ({ ...prev, processed: "" }));
        setActiveMethod("brightness_piecewise");
      },
    },
  ];

  function hexToRgb(hex) {
    const bigint = parseInt(hex.replace("#", ""), 16);
    return [(bigint >> 16) & 255, (bigint >> 8) & 255, bigint & 255];
  }

  useEffect(() => {
    if (activeMethod === "color_correction") {
      // Если активен метод — автоматически применяем коррекцию
      const timeout = setTimeout(() => {
        if (srcColor !== "#000000" && dstColor !== "#000000") {
          handleProcess("color_correction", true); // true = автообновление
        }
      }, 50); // небольшая задержка, чтобы не вызывать слишком часто

      return () => clearTimeout(timeout);
    }
  }, [dstColor, srcColor, activeMethod]);

  const handlePickColor = (event) => {
    if (activeMethod !== "color_correction") return;

    const img = event.target;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");

    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    ctx.drawImage(img, 0, 0);

    // Определяем координаты клика относительно изображения
    const rect = img.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * img.naturalWidth;
    const y = ((event.clientY - rect.top) / rect.height) * img.naturalHeight;

    const pixel = ctx.getImageData(x, y, 1, 1).data;
    const hex = rgbToHex(pixel[0], pixel[1], pixel[2]);
    setSrcColor(hex);
  };

  function rgbToHex(r, g, b) {
    return (
      "#" +
      [r, g, b]
        .map((x) => {
          const hex = x.toString(16);
          return hex.length === 1 ? "0" + hex : hex;
        })
        .join("")
    );
  }

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: "2rem",
        minHeight: "100vh",
        width: "100vw",
        padding: "40px 20px",
        fontFamily: "'Arial Black', Arial, sans-serif",
        background: "linear-gradient(135deg, #ff5f6d 0%, #ffc371 100%)",
        overflow: "hidden",
        boxSizing: "border-box",
      }}
    >
      <h1
        style={{
          fontSize: "3rem",
          textAlign: "center",
          color: "#fff",
          textShadow: "2px 2px 6px rgba(0,0,0,0.5)",
        }}
      >
        PC-Vision
      </h1>

      {/* Верхняя строка */}
      <div style={{ display: "flex", gap: "1rem", justifyContent: "center" }}>
        <input
          id="file-upload"
          type="file"
          accept="image/*"
          onChange={handleUpload}
          style={{ display: "none" }}
        />
        <label
          htmlFor="file-upload"
          style={{
            padding: "15px 30px",
            backgroundColor: "#4f46e5",
            color: "white",
            fontSize: "1.3rem",
            fontWeight: "bold",
            borderRadius: "12px",
            cursor: "pointer",
            transition: "all 0.2s",
          }}
        >
          {file ? file.name : "Выбрать файл"}
        </label>

        {images.processed && (
          <button
            onClick={handleDownload}
            style={{
              padding: "15px 35px",
              fontSize: "1.3rem",
              fontWeight: "bold",
              borderRadius: "12px",
              border: "none",
              backgroundColor: "#3b82f6",
              color: "white",
              cursor: "pointer",
              transition: "all 0.2s",
            }}
          >
            Скачать
          </button>
        )}
      </div>

      {/* Кнопки методов */}
      {file && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(4, 1fr)", // Сохраняем 4 колонки в ряду
            gap: "0.75rem", // Уменьшаем отступы между кнопками (было 1rem)
            justifyItems: "center",
            alignItems: "center",
            maxWidth: "90vw",
            margin: "0 auto",
          }}
        >
          {methods.map((m) => (
            <button
              key={m.key}
              onClick={() => {
                if (m.onClick) {
                  setActiveMethod(m.key); // обновим активный метод
                  m.onClick(); // откроем нужный UI
                } else {
                  // Закрыть все UI перед обработкой
                  setShowGammaUI(false);
                  setShowCurveUI(false);
                  handleProcess(m.key); // иначе — обычная обработка
                }
              }}
              disabled={loadingMethod !== null && loadingMethod !== m.key}
              style={{
                position: "relative",
                padding: "12px 18px", // Уменьшаем внутренние отступы (было 15px 25px)
                fontSize: "1.1rem",
                fontWeight: "bold",
                borderRadius: "12px",
                border: activeMethod === m.key ? "3px solid #22c55e" : "none",
                color: "white",
                cursor: "pointer",
                backgroundColor: activeMethod === m.key ? "#16a34a" : "#6366f1",
                boxShadow: "0 6px 12px rgba(0,0,0,0.3)",
                transition: "all 0.2s",
                whiteSpace: "nowrap",
                minWidth: "fit-content", // Подстраиваемся под текст
                margin: 0, // Убираем лишние внешние отступы у кнопок
              }}
            >
              {m.label}
              <span style={{ position: "absolute", right: "15px" }}>
                {status[m.key] === "success" && "✅"}
                {status[m.key] === "error" && "❌"}
                {status[m.key] === "loading" && (
                  <span
                    style={{
                      display: "inline-block",
                      width: "16px",
                      height: "16px",
                      border: "2px solid white",
                      borderTop: "2px solid transparent",
                      borderRadius: "50%",
                      animation: "spin 1s linear infinite",
                    }}
                  ></span>
                )}
              </span>
            </button>
          ))}
        </div>
      )}

      {/* UI для дополнительных параметров */}
      {showGammaUI && (
        <div className="flex flex-col items-center gap-4 mt-4 p-4 bg-gray-900 rounded-2xl shadow-lg max-w-lg mx-auto">
          <h3 className="text-xl font-bold text-white">Гамма-коррекция</h3>

          <p className="text-gray-300 text-sm text-center max-w-md">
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

              // очищаем предыдущий таймер
              if (debounceGamma) clearTimeout(debounceGamma);

              // запускаем новый с небольшой задержкой
              const t = setTimeout(() => {
                handleProcess("gamma_correction", { gamma: val }, true); // auto=true → не сбрасывает activeMethod
              }, 300);

              setDebounceGamma(t);
            }}
            className="w-64 accent-green-500"
          />

          <span className="text-white text-lg">γ = {gammaValue.toFixed(1)}</span>
        </div>
      )}

      {/* График справа, показывается только при кусочно-линейной коррекции */}
      {showCurveUI && (
        <div
          style={{
            background: "#1f2937",
            padding: "20px",
            borderRadius: "16px",
            boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "flex-start",
            width: "420px",
            marginLeft: "1rem",
          }}
        >
          <h3 style={{ color: "#fff", fontSize: "1.2rem", marginBottom: "6px" }}>
            Кусочно-линейная коррекция
          </h3>
          <p style={{ color: "#d1d5db", fontSize: "0.85rem", marginBottom: "12px", textAlign: "center" }}>
            Перетаскивай точки на графике.<br />Изображение обновляется сразу.
          </p>

          <CurveEditor
            width={360}
            height={360}
            points={curvePoints}
            onChange={(newPoints) => {
              setCurvePoints(newPoints);
              handleProcess("brightness_piecewise", { points: newPoints }, true);
            }}
          />

          <div style={{ display: "flex", gap: "8px", marginTop: "12px" }}>
            <button
              onClick={() => {
                const last = curvePoints[curvePoints.length - 1];
                const newX = Math.min(255, last[0] + 30);
                const newY = Math.max(0, last[1] - 30);
                const updated = [...curvePoints, [newX, newY]].sort((a, b) => a[0] - b[0]);
                setCurvePoints(updated);
                handleProcess("brightness_piecewise", { points: updated }, true);
              }}
              style={{
                background: "#10b981",
                color: "white",
                fontWeight: "bold",
                padding: "6px 10px",
                borderRadius: "8px",
                border: "none",
                cursor: "pointer",
              }}
            >
              ➕ Точка
            </button>

            <button
              onClick={() => {
                if (curvePoints.length <= 2) return;
                const updated = curvePoints.slice(0, -1);
                setCurvePoints(updated);
                handleProcess("brightness_piecewise", { points: updated }, true);
              }}
              style={{
                background: "#ef4444",
                color: "white",
                fontWeight: "bold",
                padding: "6px 10px",
                borderRadius: "8px",
                border: "none",
                cursor: "pointer",
              }}
            >
              ➖ Точка
            </button>
          </div>
        </div>
      )}

      {/* Панель выбора цветов для коррекции */}
      {activeMethod === "color_correction" && (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: "1rem",
            marginTop: "1rem",
          }}
        >
          <div style={{ display: "flex", gap: "1.5rem", alignItems: "center" }}>
            <div style={{ textAlign: "center", color: "white" }}>
              <label>Исходный цвет</label>
              <input
                type="color"
                value={srcColor}
                onChange={(e) => setSrcColor(e.target.value)}
                style={{
                  width: "40px",
                  height: "40px",
                  borderRadius: "50%",
                  border: "none",
                  cursor: "pointer",
                  marginLeft: "8px",
                }}
              />
            </div>

            <div style={{ textAlign: "center", color: "white" }}>
              <label>Целевой цвет</label>
              <input
                type="color"
                value={dstColor}
                onChange={(e) => setDstColor(e.target.value)}
                style={{
                  width: "40px",
                  height: "40px",
                  borderRadius: "50%",
                  border: "none",
                  cursor: "pointer",
                  marginLeft: "8px",
                }}
              />
            </div>
          </div>

          <p className="text-sm text-gray-300 mt-2 text-center">
            💡 Кликни на оригинальном изображении, чтобы выбрать исходный цвет.
          </p>
        </div>
      )}

      {/* Изображения */}
      {(file || images.processed) && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "2rem",
            flexWrap: "wrap",
            width: "100%",
            flexGrow: 1,
            maxHeight: "70vh",
            overflow: "hidden",
          }}
        >
          {images.original && (
            <div style={{ textAlign: "center" }}>
              <h3
                style={{
                  color: "#fffc00",
                  fontSize: "2rem",
                  marginBottom: "10px",
                }}
              >
                Оригинал
              </h3>
              <img
                src={images.original}
                alt="Original"
                className="rounded-xl shadow-lg cursor-crosshair"
                onClick={handlePickColor}
                style={{
                  maxWidth: "40vw",
                  maxHeight: "60vh",
                  objectFit: "contain",
                  borderRadius: "12px",
                  boxShadow: "0 8px 20px rgba(0,0,0,0.4)",
                }}
              />
            </div>
          )}

          {images.processed && (
            <div style={{ textAlign: "center" }}>
              <h3
                style={{
                  color: "#fffc00",
                  fontSize: "2rem",
                  marginBottom: "10px",
                }}
              >
                Обработанное
              </h3>
              <img
                src={images.processed}
                alt="Processed"
                className={`fade-image ${fade ? "hidden" : ""}`}
                style={{
                  maxWidth: "40vw",
                  maxHeight: "60vh",
                  objectFit: "contain",
                  borderRadius: "12px",
                  boxShadow: "0 8px 20px rgba(0,0,0,0.4)",
                }}
              />
            </div>
          )}
        </div>
      )}

      <style>{`
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }

        .fade-image {
          transition: opacity 0.15s ease-in-out;
          opacity: 1;
        }

        .fade-image.hidden {
          opacity: 0;
        }
      `}</style>
    </div>
  );
}
