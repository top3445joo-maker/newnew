let tg = window.Telegram.WebApp;

tg.expand();

tg.MainButton.textColor = "#FFFFFF";
tg.MainButton.color = "#2b6cb0";

let data = JSON.parse(new URLSearchParams(location.search).get("d") || '{"name": "игрок", "points": 0, "tasks": []}');
let i = 0;
let points = data.points;
let answers = [];

let task = document.getElementById("task");
let answer = document.getElementById("answer");
let result = document.getElementById("result");
let options = document.getElementById("options");
let input = document.getElementById("input");
let btnCheck = document.getElementById("btn-check");

let playerName = data.name;
if (tg.initDataUnsafe.user) {
  playerName = tg.initDataUnsafe.user.first_name;
}
document.getElementById("name").innerText = playerName;
document.getElementById("name2").innerText = playerName;

function showPoints() {
  document.getElementById("points").innerText = points;
  document.getElementById("points2").innerText = points;
}

function showTask() {
  answer.value = "";
  result.innerText = "";
  options.innerHTML = "";
  input.style.display = "block";
  tg.MainButton.hide();

  if (i >= data.tasks.length) {
    task.innerText = "Задачи на сегодня закончились";
    return;
  }

  task.innerText = data.tasks[i].text;

  if (data.tasks[i].options) {
    input.style.display = "none";
    let list = data.tasks[i].options.split(";");
    for (let k = 0; k < list.length; k++) {
      let btn = document.createElement("button");
      btn.innerText = list[k];
      btn.addEventListener("click", function () {
        answer.value = list[k];
        check();
      });
      options.appendChild(btn);
    }
  }
}

function check() {
  if (i >= data.tasks.length || answers.length > i) return;
  let text = answer.value.trim();
  if (text == "") return;

  answers.push({ id: data.tasks[i].id, answer: text });

  if (text.replace(",", ".") == data.tasks[i].answer.replace(",", ".")) {
    points = points + 10;
    result.innerText = "Верно!";
  } else {
    result.innerText = "Неверно, ответ " + data.tasks[i].answer;
  }
  showPoints();

  if (i < data.tasks.length - 1) {
    tg.MainButton.setText("Следующая задача");
  } else {
    tg.MainButton.setText("Сохранить очки");
  }
  tg.MainButton.show();
}

btnCheck.addEventListener("click", check);

Telegram.WebApp.onEvent("mainButtonClicked", function () {
  i = i + 1;
  if (i < data.tasks.length) {
    showTask();
  } else {
    tg.sendData(JSON.stringify({ answers: answers }));
  }
});

showPoints();
showTask();
