/**
 * Teacher-authored open question sets.
 * Firestore: open_sets/{id}
 * Images: HTTPS URLs only (no Firebase Storage upload)
 * Local fallback: localStorage geoland_open_sets
 *
 * Localised fields: title, description, question text and modelAnswer may be a plain
 * string (legacy, treated as Kazakh) or a { kk, en, ru } map. Use OpenSets.text(v) to display.
 */
const OPEN_SET_LANGS = ["kk", "ru", "en"];

/** Plain string -> { kk: string, ru: "", en: "" }; map -> trimmed copy of its kk/ru/en */
function openSetLangMap(v) {
  const out = { kk: "", ru: "", en: "" };
  if (v && typeof v === "object") {
    OPEN_SET_LANGS.forEach((l) => {
      out[l] = v[l] == null ? "" : String(v[l]).trim();
    });
  } else if (v != null) {
    out.kk = String(v).trim();
  }
  return out;
}

/**
 * Value to store: a plain string when only Kazakh is filled (legacy shape),
 * otherwise a { kk, ru, en } map holding the non-empty languages.
 */
function openSetStoreValue(v) {
  const m = openSetLangMap(v);
  if (!m.ru && !m.en) return m.kk;
  const out = {};
  OPEN_SET_LANGS.forEach((l) => {
    if (m[l]) out[l] = m[l];
  });
  return out;
}

/** True if any language of the value has text */
function openSetHasText(v) {
  const m = openSetLangMap(v);
  return !!(m.kk || m.ru || m.en);
}

/** Display text for the current (or given) language, falling back to Kazakh, then any filled language */
function openSetText(v, lang) {
  if (v == null) return "";
  if (typeof v !== "object") return String(v);
  const L = lang || (window.Lang && Lang.current) || "kk";
  return v[L] || v.kk || v.ru || v.en || "";
}

const OpenSets = {
  LS_KEY: "geoland_open_sets",

  _uid(prefix) {
    return (
      (prefix || "x") +
      "_" +
      Date.now().toString(36) +
      "_" +
      Math.random().toString(36).slice(2, 8)
    );
  },

  async _ready() {
    await Storage.init();
  },

  _readLocal() {
    try {
      return JSON.parse(localStorage.getItem(this.LS_KEY) || "[]");
    } catch {
      return [];
    }
  },

  _writeLocal(list) {
    localStorage.setItem(this.LS_KEY, JSON.stringify(list));
  },

  _totalPoints(questions) {
    return (questions || []).reduce((s, q) => s + (Number(q.points) || 1), 0);
  },

  async listAll() {
    await this._ready();
    if (Storage.mode === "firebase" && Storage._db) {
      try {
        const snap = await Storage._db.collection("open_sets").orderBy("updatedAt", "desc").get();
        return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
      } catch (e) {
        // fallback without index / empty
        console.warn("open_sets orderBy failed", e);
        const snap = await Storage._db.collection("open_sets").get();
        return snap.docs
          .map((d) => ({ id: d.id, ...d.data() }))
          .sort((a, b) => (b.updatedAt || "").localeCompare(a.updatedAt || ""));
      }
    }
    return this._readLocal().sort((a, b) =>
      (b.updatedAt || "").localeCompare(a.updatedAt || "")
    );
  },

  async listPublished() {
    const all = await this.listAll();
    return all.filter((s) => s.published);
  },

  async listPublishedByCategory(categoryId) {
    const all = await this.listPublished();
    if (!categoryId) return all;
    return all.filter((s) => s.category === categoryId);
  },

  async get(id) {
    await this._ready();
    if (!id) return null;
    if (Storage.mode === "firebase" && Storage._db) {
      const snap = await Storage._db.collection("open_sets").doc(id).get();
      if (!snap.exists) return null;
      return { id: snap.id, ...snap.data() };
    }
    return this._readLocal().find((x) => x.id === id) || null;
  },

  async save(set, username) {
    await this._ready();
    const now = new Date().toISOString();
    const questions = (set.questions || []).map((q, i) => ({
      id: q.id || this._uid("oq"),
      order: i,
      text: openSetStoreValue(q.text),
      points: Math.max(0.5, Number(q.points) || 1),
      imageUrl: q.imageUrl || "",
      modelAnswer: openSetStoreValue(q.modelAnswer),
    }));
    const category = String(set.category || "").trim();
    const doc = {
      id: set.id || this._uid("os"),
      title: openSetHasText(set.title) ? openSetStoreValue(set.title) : "Open set",
      description: openSetStoreValue(set.description),
      category: category || "mixed",
      published: !!set.published,
      createdBy: set.createdBy || username || "nursultan.utebayev",
      createdAt: set.createdAt || now,
      updatedAt: now,
      questions,
      totalPoints: this._totalPoints(questions),
      questionCount: questions.length,
    };

    if (Storage.mode === "firebase" && Storage._db) {
      await Storage._db.collection("open_sets").doc(doc.id).set(doc, { merge: true });
    } else {
      const list = this._readLocal();
      const i = list.findIndex((x) => x.id === doc.id);
      if (i >= 0) list[i] = doc;
      else list.push(doc);
      this._writeLocal(list);
    }
    return doc;
  },

  async delete(id) {
    await this._ready();
    if (Storage.mode === "firebase" && Storage._db) {
      await Storage._db.collection("open_sets").doc(id).delete();
      return true;
    }
    this._writeLocal(this._readLocal().filter((x) => x.id !== id));
    return true;
  },

  async setPublished(id, published) {
    const set = await this.get(id);
    if (!set) return null;
    set.published = !!published;
    return this.save(set, set.createdBy);
  },

  /** Normalize set to shape open-runner expects */
  toTask(set) {
    if (!set) return null;
    const questions = (set.questions || []).map((q) => ({
      id: q.id,
      points: q.points || 1,
      text: q.text, // string OK for tField
      imageUrl: q.imageUrl || "",
      modelAnswer: q.modelAnswer || "",
      rubric: q.modelAnswer
        ? ""
        : "Grade using the question, geography olympiad standards, and the student answer. Partial credit allowed.",
    }));
    return {
      id: set.id,
      title: set.title,
      description: set.description || "",
      category: set.category || "",
      // Per-language map (not resolved here) so the intro follows the language switcher on re-render
      intro: {
        kk: "Жауаптарыңызды толық жазыңыз. ЖИ алдын ала бағалайды; мұғалім түзете алады.",
        en: "Write full answers. AI will draft a score; your teacher can adjust it.",
        ru: "Пишите развёрнутые ответы. ИИ поставит предварительный балл; учитель может его изменить.",
      },
      totalPoints: set.totalPoints || this._totalPoints(questions),
      questions,
      source: "dynamic",
    };
  },
};

/**
 * Title to show for a submission in the current language.
 * Teacher-made sets (os_...) store a Kazakh-only title snapshot, so prefer the set's
 * current (possibly translated) title when it was looked up; otherwise the snapshot.
 */
function openSetSubmissionTitle(sub) {
  if (sub && sub._setTitle) {
    const v = openSetText(sub._setTitle);
    if (v) return v;
  }
  return sub && sub.taskTitle ? openSetText(sub.taskTitle) : "";
}

/**
 * Look up current titles of teacher-made sets referenced by submissions (os_... ids)
 * and store them on sub._setTitle (string or { kk, ru, en } map).
 */
async function openSetResolveSubmissionTitles(list) {
  const needs = (list || []).filter((s) => s && /^os_/.test(s.taskId || ""));
  const ids = [...new Set(needs.map((s) => s.taskId))];
  const titles = {};
  await Promise.all(
    ids.map(async (id) => {
      try {
        const set = await OpenSets.get(id);
        if (set && set.title) titles[id] = set.title;
      } catch (e) {
        console.warn("open set lookup failed", id, e);
      }
    })
  );
  needs.forEach((s) => {
    if (titles[s.taskId]) s._setTitle = titles[s.taskId];
  });
}

OpenSets.langs = OPEN_SET_LANGS;
OpenSets.langMap = openSetLangMap;
OpenSets.storeValue = openSetStoreValue;
OpenSets.text = openSetText;
OpenSets.submissionTitle = openSetSubmissionTitle;
OpenSets.resolveSubmissionTitles = openSetResolveSubmissionTitles;

window.OpenSets = OpenSets;
