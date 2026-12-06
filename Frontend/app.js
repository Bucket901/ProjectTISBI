// Set the backend origin when /api/tasks is ready; this enables the server mode.
const API_BASE_URL = "";

const agents = [
  { name: "Координатор", zone: "Reception", orbit: "35deg 67deg 8m", badge: "Координатор принимает задачу" },
  { name: "Методист", zone: "MethodRoom", orbit: "45deg 62deg 5m", badge: "Методист разбирает требования" },
  { name: "Планировщик", zone: "ScheduleRoom", orbit: "-18deg 62deg 5m", badge: "Планировщик собирает ограничения" },
  { name: "Куратор", zone: "CuratorRoom", orbit: "-58deg 68deg 5m", badge: "Куратор готовит план действий" },
  { name: "Ревьюер", zone: "MeetingRoom", orbit: "5deg 70deg 5m", badge: "Ревьюер проверяет результат" }
];

const modeCopy = {
  mock: {
    hint: "Демо-режим: покажем пример работы агентов. Ответ не генерируется настоящей нейросетью.",
    button: "Запустить имитацию"
  },
  manual: {
    hint: "Ручной режим: заполните данные, сформируйте черновик и внесите итог самостоятельно. Агенты не запускаются.",
    button: "Подготовить ручной черновик"
  },
  replay: {
    hint: "Оффлайн-демо: локальный пример формируется без сервера и нейросети. Введённая задача попадёт в отчёт.",
    button: "Воспроизвести демо"
  },
  server: {
    hint: "Задача и введённые данные отправляются на серверный обработчик.",
    button: "Отправить на сервер"
  }
};

let currentMode = "mock";
let currentStep = 0;
let playing = false;
let timer = null;
let speed = 1;
let currentMarkdown = "";
let currentTitle = "";

const viewer = document.querySelector("#officeViewer");
const badge = document.querySelector("#agentBadge");
const badgeText = document.querySelector("#badgeText");
const progressBar = document.querySelector("#progressBar");
const stepCounter = document.querySelector("#stepCounter");
const stepName = document.querySelector("#stepName");
const playButton = document.querySelector("#playButton");
const systemStatus = document.querySelector("#systemStatus");
const runButton = document.querySelector("#runButton");
const timelineSteps = document.querySelector("#timelineSteps");
const resultTitle = document.querySelector("#resultTitle");
const resultLabel = document.querySelector("#resultLabel");
const resultNote = document.querySelector("#resultNote");
const resultText = document.querySelector("#resultText");
const manualResultField = document.querySelector("#manualResultField");
const manualResultInput = document.querySelector("#manualResultInput");

function collectTask() {
  return {
    role: document.querySelector("#roleSelect").value,
    group: document.querySelector("#groupInput").value.trim(),
    subject: document.querySelector("#subjectInput").value.trim(),
    deadline: document.querySelector("#deadlineInput").value.trim(),
    prompt: document.querySelector("#taskInput").value.trim(),
    context: document.querySelector("#contextInput").value.trim()
  };
}

function setMode(mode) {
  currentMode = mode;
  document.querySelector('[data-mode="server"]').disabled = !API_BASE_URL;
  document.querySelectorAll(".mode-switch button").forEach(button => {
    button.classList.toggle("active", button.dataset.mode === mode);
  });
  document.querySelector("#modeHint").textContent = modeCopy[mode].hint;
  runButton.textContent = modeCopy[mode].button;
  document.querySelector(".player").hidden = mode === "manual";
  if (mode === "manual") {
    badgeText.textContent = "Ручной режим — агенты не запущены";
    badge.classList.add("hidden");
    systemStatus.textContent = "Ручной режим";
  } else {
    systemStatus.textContent = mode === "replay" ? "Demo Replay готов" : "Демо-агенты готовы";
  }
}

function identifyScenario(prompt) {
  const text = prompt.toLocaleLowerCase("ru");
  if (/мероприяти|праздник|встреч|конференц|событи/.test(text)) return "event";
  if (/чернов|пояснительн|оформлен|отч[её]т|провер.*работ/.test(text)) return "document";
  if (/долг|пропуск|задолж/.test(text)) return "debts";
  if (/консультац|пересдач|экзамен|зач[её]т/.test(text)) return "consultation";
  return "general";
}

function makeScenario(payload, replay) {
  const kind = identifyScenario(payload.prompt);
  const groupLine = payload.group ? `Группа: ${payload.group}` : "Группа: не указана";
  const subjectLine = payload.subject ? `Предмет: ${payload.subject}` : "Предмет: не указан";
  const deadlineLine = payload.deadline ? `Срок: ${payload.deadline}` : "Срок: не указан";
  const contextLine = payload.context ? `Дополнительные данные: ${payload.context}` : "Дополнительные данные не предоставлены.";

  const scenarios = {
    debts: {
      title: "Черновой план закрытия задолженностей",
      actions: [
        "Составить перечень пропусков и долгов по каждому предмету.",
        "Уточнить у преподавателей необходимые работы и порядок сдачи.",
        "Согласовать консультации, затем отмечать выполненные пункты."
      ],
      steps: [
        "Запрос разобран; для плана нужны список долгов и приоритеты.",
        "Сформирован чек-лист работ; конкретные требования нужно сверить с преподавателями.",
        "Предложено согласовать доступные окна. Расписание колледжа не подключено.",
        "План разбит на выполнимые пункты и контрольные отметки.",
        "Проверено, что отсутствующие сведения отмечены для уточнения."
      ]
    },
    event: {
      title: "Черновой план подготовки мероприятия",
      actions: [
        "Уточнить дату, аудиторию, формат и ответственных.",
        "Собрать список задач: площадка, материалы, анонс и регистрация.",
        "Сверить выбранное время с расписанием и согласовать его с ответственными."
      ],
      steps: [
        "Запрос разбит на дату, формат, аудиторию и ожидаемый результат.",
        "Собран список организационных материалов и учебных ограничений.",
        "Подготовлены пункты для проверки расписания; фактическое расписание недоступно.",
        "Задачи можно распределить между организаторами с ответственными и сроками.",
        "Проверено, что дата и доступность площадки требуют подтверждения."
      ]
    },
    document: {
      title: "Черновой план проверки учебной работы",
      actions: [
        "Проверить структуру работы и наличие обязательных разделов.",
        "Сверить оформление, подписи, источники и соответствие заданию.",
        "Исправлять замечания по приоритету и повторно пройти чек-лист."
      ],
      steps: [
        "Запрос разобран; для содержательной проверки нужен текст работы.",
        "Подготовлен общий чек-лист структуры и оформления.",
        "Определены этапы проверки и желаемый срок.",
        "Зафиксированы замечания, которые пользователь добавит после проверки черновика.",
        "Итог не содержит выдуманных замечаний к не предоставленному документу."
      ]
    },
    consultation: {
      title: "Черновой план консультации или пересдачи",
      actions: [
        "Уточнить дисциплину, тему, формат и требования преподавателя.",
        "Подготовить вопросы и необходимые материалы к консультации.",
        "Подтвердить дату, время и порядок пересдачи у преподавателя."
      ],
      steps: [
        "Запрос принят; выделены дисциплина, желаемый срок и цель.",
        "Подготовлен список данных, которые нужно взять на консультацию.",
        "Время предлагается согласовать напрямую: доступ к расписанию отсутствует.",
        "Собран краткий список подготовки и последующих действий.",
        "Проверено, что точные дата и правила требуют подтверждения."
      ]
    },
    general: {
      title: "Черновой план выполнения задачи",
      actions: [
        "Уточнить ожидаемый результат и критерии готовности.",
        "Разделить задачу на небольшие действия с ответственными и сроками.",
        "Проверить результат по исходным требованиям перед завершением."
      ],
      steps: [
        "Запрос принят; выделены цель и ожидаемый результат.",
        "Составлен общий список требований для проверки.",
        "Предложено определить ограничения и необходимые сроки.",
        "Действия можно распределить между участниками.",
        "Итог проверен на полноту исходных данных."
      ]
    }
  };

  const scenario = scenarios[kind];
  const actions = scenario.actions.map(action => `- [ ] ${action}`).join("\n");
  const markdown = [
    `# ${scenario.title}`,
    "",
    "> Демонстрационная имитация. Это не ответ нейросети и не проверка базы знаний колледжа.",
    "",
    `- ${groupLine}`,
    `- ${subjectLine}`,
    `- ${deadlineLine}`,
    "",
    "## Задача",
    payload.prompt,
    "",
    "## Дополнительные данные",
    payload.context || "Не указаны.",
    "",
    "## Предлагаемые действия",
    actions,
    "",
    "## Что нужно подтвердить",
    "- Актуальные правила, расписание, даты и требования у ответственного преподавателя или куратора.",
    "- Если нужен разбор документа, приложить его текст или файл в будущей версии приложения.",
    ""
  ].join("\n");

  return {
    title: scenario.title,
    label: replay ? "DEMO REPLAY" : "ИМИТАЦИЯ",
    note: replay
      ? "Оффлайн-пример сформирован локально, а не загружен из сохранённого прогона или ответа нейросети."
      : "Примерный результат сформирован локальными правилами по ключевым словам. Проверьте факты и требования.",
    markdown,
    steps: scenario.steps.map((description, index) => ({ ...agents[index], description }))
  };
}

function makeManualDraft(payload) {
  const roleLabels = {
    student: "Студент",
    teacher: "Преподаватель",
    curator: "Куратор",
    council: "Студсовет"
  };
  const markdown = [
    "# Ручной черновик",
    "",
    `- Роль: ${roleLabels[payload.role] || payload.role}`,
    `- Группа: ${payload.group || "не указана"}`,
    `- Предмет: ${payload.subject || "не указан"}`,
    `- Срок: ${payload.deadline || "не указан"}`,
    "",
    "## Задача",
    payload.prompt,
    "",
    "## Исходные данные",
    payload.context || "Не указаны.",
    "",
    "## Итог / план действий",
    "- [Заполните результат вручную]",
    ""
  ].join("\n");

  return {
    title: "Ручной черновик задачи",
    label: "РУЧНОЙ РЕЖИМ",
    note: "Это шаблон из введённых данных. Дополните его своим результатом — никаких агентов или ИИ здесь нет.",
    markdown
  };
}

async function submitTaskToServer(payload) {
  const response = await fetch(`${API_BASE_URL}/api/tasks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    throw new Error(`Сервер вернул ошибку ${response.status}.`);
  }

  const data = await response.json();
  if (!Array.isArray(data.steps) || !data.final_deliverable) {
    throw new Error("Сервер вернул ответ в неподдерживаемом формате.");
  }

  const agentNames = {
    coordinator: "Координатор",
    methodist: "Методист",
    planner: "Планировщик",
    curator: "Куратор",
    reviewer: "Ревьюер"
  };
  const finalDeliverable = typeof data.final_deliverable === "string"
    ? data.final_deliverable
    : JSON.stringify(data.final_deliverable, null, 2);

  return {
    title: data.title || "Результат задачи",
    label: "СЕРВЕР",
    note: "Результат получен от серверного обработчика.",
    markdown: finalDeliverable,
    steps: data.steps.map((step, index) => {
      const agent = agents.find(item => item.zone === step.target_zone) || agents[index % agents.length];
      return {
        ...agent,
        name: agentNames[step.agent_id] || step.agent_name || agent.name,
        zone: step.target_zone || step.zone || agent.zone,
        badge: step.status_badge || step.speech,
        description: step.findings || step.speech || "Шаг завершён."
      };
    })
  };
}

async function processTask(payload, mode) {
  if (mode === "manual") return makeManualDraft(payload);
  if (mode === "server") return submitTaskToServer(payload);
  return makeScenario(payload, mode === "replay");
}

function renderTimeline(scenario, manual = false) {
  timelineSteps.replaceChildren();
  const entries = manual
    ? [{ name: "Ручной ввод", zone: "Без ИИ", description: "Подготовлен черновик из заполненных полей. Дополните его во вкладке «Готовый результат»." }]
    : scenario.steps;

  entries.forEach((step, index) => {
    const article = document.createElement("article");
    article.className = `step${index === 0 ? " active" : ""}`;
    article.dataset.index = String(index);

    const number = document.createElement("div");
    number.className = "step-number";
    number.textContent = String(index + 1).padStart(2, "0");

    const card = document.createElement("div");
    card.className = "step-card";

    const name = document.createElement("div");
    name.className = "step-name";
    name.append(document.createTextNode(step.name));

    const zone = document.createElement("span");
    zone.className = "step-zone";
    zone.textContent = step.zone;
    name.append(zone);

    const description = document.createElement("p");
    description.className = "step-text";
    description.textContent = step.description;

    card.append(name, description);
    article.append(number, card);
    timelineSteps.append(article);
  });
}

function showResult(result, manual = false) {
  currentTitle = result.title;
  currentMarkdown = result.markdown;
  resultTitle.textContent = result.title;
  resultLabel.textContent = result.label;
  resultNote.textContent = result.note;
  resultText.textContent = result.markdown;
  resultText.hidden = manual;
  manualResultField.hidden = !manual;
  manualResultInput.value = manual ? result.markdown : "";
  document.querySelector('[data-tab="result"]').click();
}

function renderStep(index, scenario) {
  currentStep = Math.max(0, Math.min(index, scenario.steps.length - 1));
  const step = scenario.steps[currentStep];

  document.querySelectorAll(".step").forEach((item, itemIndex) => {
    item.classList.toggle("active", itemIndex === currentStep);
    item.classList.toggle("done", itemIndex < currentStep);
  });

  badgeText.textContent = step.badge || `${step.name} выполняет шаг`;
  badge.classList.remove("hidden");
  stepCounter.textContent = `Шаг ${currentStep + 1} из ${scenario.steps.length}`;
  stepName.textContent = step.name;
  progressBar.style.width = `${((currentStep + 1) / scenario.steps.length) * 100}%`;
  viewer.setAttribute("camera-orbit", step.orbit || agents[currentStep % agents.length].orbit);
  clearTimeout(badge.hideTimer);
  badge.hideTimer = setTimeout(() => badge.classList.add("hidden"), 3200);
}

function stopPlayback(status = "Пауза") {
  playing = false;
  clearInterval(timer);
  timer = null;
  playButton.textContent = "▶";
  systemStatus.textContent = status;
}

function startPlayback(scenario) {
  if (!scenario?.steps?.length) return;
  if (currentStep >= scenario.steps.length - 1) renderStep(0, scenario);
  playing = true;
  playButton.textContent = "Ⅱ";
  systemStatus.textContent = "Демо-агенты выполняют задачу";
  timer = setInterval(() => {
    if (currentStep >= scenario.steps.length - 1) {
      stopPlayback("Демо-результат готов");
      document.querySelector('[data-tab="result"]').click();
      return;
    }
    renderStep(currentStep + 1, scenario);
  }, 2200 / speed);
}

let activeScenario = null;

playButton.addEventListener("click", () => {
  if (!activeScenario) return;
  if (playing) {
    stopPlayback();
  } else {
    startPlayback(activeScenario);
  }
});

document.querySelectorAll(".camera-tools button").forEach(button => {
  button.addEventListener("click", () => viewer.setAttribute("camera-orbit", button.dataset.camera));
});

document.querySelectorAll(".preset").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelector("#taskInput").value = button.dataset.prompt;
    document.querySelector("#taskInput").focus();
  });
});

document.querySelectorAll(".mode-switch button").forEach(button => {
  button.addEventListener("click", () => {
    stopPlayback();
    setMode(button.dataset.mode);
  });
});

document.querySelectorAll(".tab").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(item => item.classList.remove("active"));
    document.querySelectorAll(".tab-content").forEach(item => item.classList.remove("active"));
    button.classList.add("active");
    document.querySelector(`#${button.dataset.tab}`).classList.add("active");
  });
});

document.querySelector("#speedButton").addEventListener("click", event => {
  speed = speed === 1 ? 1.5 : speed === 1.5 ? 2 : 1;
  event.currentTarget.textContent = `${speed}×`;
  if (playing && activeScenario) {
    stopPlayback("Пауза");
    startPlayback(activeScenario);
  }
});

runButton.addEventListener("click", async () => {
  const payload = collectTask();
  const promptInput = document.querySelector("#taskInput");
  if (!payload.prompt) {
    promptInput.setCustomValidity("Опишите задачу перед запуском.");
    promptInput.reportValidity();
    promptInput.addEventListener("input", () => promptInput.setCustomValidity(""), { once: true });
    return;
  }

  stopPlayback("Подготавливаю результат");
  runButton.disabled = true;
  runButton.textContent = "Подготовка...";
  try {
    const result = await processTask(payload, currentMode);
    if (currentMode === "manual") {
      activeScenario = null;
      renderTimeline(null, true);
      showResult(result, true);
      systemStatus.textContent = "Ручной черновик готов";
    } else {
      activeScenario = result;
      renderTimeline(result);
      currentStep = 0;
      renderStep(0, result);
      showResult(result);
      document.querySelector('[data-tab="timeline"]').click();
      startPlayback(result);
    }
  } catch (error) {
    systemStatus.textContent = "Не удалось обработать задачу";
    resultTitle.textContent = "Не удалось получить результат";
    resultLabel.textContent = "ОШИБКА";
    resultNote.textContent = error instanceof Error ? error.message : "Неизвестная ошибка обработки.";
    resultText.textContent = "";
    resultText.hidden = false;
    manualResultField.hidden = true;
    document.querySelector('[data-tab="result"]').click();
  } finally {
    runButton.disabled = false;
    runButton.textContent = modeCopy[currentMode].button;
  }
});

manualResultInput.addEventListener("input", () => {
  currentMarkdown = manualResultInput.value;
});

document.querySelector("#copyButton").addEventListener("click", async event => {
  const text = manualResultField.hidden ? currentMarkdown : manualResultInput.value;
  if (!text.trim()) {
    resultNote.textContent = "Пока нечего копировать: сначала сформируйте результат.";
    return;
  }
  try {
    await navigator.clipboard.writeText(text);
    event.currentTarget.textContent = "Скопировано";
    setTimeout(() => event.currentTarget.textContent = "Копировать", 1600);
  } catch {
    resultNote.textContent = "Браузер запретил доступ к буферу обмена. Выделите текст результата и скопируйте вручную.";
  }
});

document.querySelector("#downloadButton").addEventListener("click", () => {
  const text = manualResultField.hidden ? currentMarkdown : manualResultInput.value;
  if (!text.trim()) {
    resultNote.textContent = "Пока нечего скачивать: сначала сформируйте результат.";
    return;
  }
  const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${(currentTitle || "result").toLocaleLowerCase("ru").replace(/[^a-zа-я0-9]+/gi, "-").replace(/^-|-$/g, "") || "result"}.md`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

setMode(currentMode);
