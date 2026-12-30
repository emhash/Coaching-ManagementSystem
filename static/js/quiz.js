/* data-countdown="seconds": shows time left and submits the form at zero.
   data-sample-quiz: marks the public sample in the browser; nothing is sent. */
const bn = (value) => String(value).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);

document.querySelectorAll("[data-countdown]").forEach((form) => {
  const box = form.querySelector("[data-time-left]");
  const end = Date.now() + Number(form.dataset.countdown) * 1000;
  const tick = () => {
    const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    box.textContent = bn(`${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`);
    box.closest(".timer").classList.toggle("ending", left <= 60);
    if (left === 0) {
      clearInterval(timer);
      form.submit();
    }
  };
  const timer = setInterval(tick, 500);
  tick();
});

document.querySelectorAll("[data-sample-quiz]").forEach((form) => {
  const result = form.querySelector(".sheet-result");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const questions = [...form.querySelectorAll(".omr-question")];
    let right = 0;
    questions.forEach((question) => {
      question.querySelectorAll(".bubble").forEach((label) => {
        const input = label.querySelector("input");
        const correct = "correct" in input.dataset;
        label.classList.toggle("right", correct);
        label.classList.toggle("wrong", input.checked && !correct);
        if (input.checked && correct) right += 1;
        input.disabled = true;
      });
    });
    result.textContent = `${bn(questions.length)}টির মধ্যে ${bn(right)}টি ঠিক হয়েছে।`;
    form.querySelector("[type=submit]").hidden = true;
    form.querySelector("[type=reset]").hidden = false;
  });
  form.addEventListener("reset", () => {
    form.querySelectorAll(".bubble").forEach((label) => label.classList.remove("right", "wrong"));
    form.querySelectorAll("input").forEach((input) => { input.disabled = false; });
    result.textContent = "";
    form.querySelector("[type=submit]").hidden = false;
    form.querySelector("[type=reset]").hidden = true;
  });
});
