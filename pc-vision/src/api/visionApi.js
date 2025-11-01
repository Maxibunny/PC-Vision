import axios from "axios";

const API_BASE = "http://127.0.0.1:8000/api";

/**
 * @param {File} file
 * @param {string} method
 * @param {Object} extra - дополнительные параметры, например { gamma: 1.2 } или { points: [[0,0],[128,128],[255,255]] }
 * @param {Array} Rsrc,Rdst - для color_correction (если нужно)
 */
export async function processImage(file, method = "grayscale_weighted", extra = {}, Rsrc, Rdst) {
  const formData = new FormData();
  formData.append("image", file);
  formData.append("method", method);

  // color correction
  if (method === "color_correction" && Rsrc && Rdst) {
    formData.append("Rsrc", Rsrc.join(","));
    formData.append("Rdst", Rdst.join(","));
  }

  // gamma
  if (method === "gamma_correction" && extra.gamma !== undefined) {
    formData.append("gamma", String(extra.gamma));
  }

  // brightness piecewise: если extra.points — массив, сериализуем как "x,y;x,y;..."
  if (method === "brightness_piecewise" && extra.points) {
    if (Array.isArray(extra.points)) {
      const serialized = extra.points.map(([x, y]) => `${Math.round(x)},${Math.round(y)}`).join(";");
      formData.append("points", serialized);
    } else if (typeof extra.points === "string") {
      // если вдруг уже строка — просто отправляем её
      formData.append("points", extra.points);
    }
  }

  try {
    const response = await axios.post(`${API_BASE}/process-image/`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return response.data;
  } catch (error) {
    console.error("Ошибка при обработке изображения:", error);
    throw error;
  }
}
