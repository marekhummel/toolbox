intervalId = setInterval(function () {window.scrollTo(0, document.body.scrollHeight);}, 100);

// ----------------

clearInterval(intervalId);

// ----------------

const months = {
  "Januar": "01",
  "Februar": "02",
  "März":"03",
  "April":"04",
  "Mai":"05",
  "Juni":"06",
  "Juli":"07",
  "August":"08",
  "September":"09",
  "Oktober": "10",
  "November": "11",
  "Dezember": "12",
}

function parseDate(date) {
  let numbersOnly = date.replace(/ ([a-zA-ZäöüÄÖÜß]+) /g, (m, i) => i in months ? `${months[i]}/` : m);
  return numbersOnly.replace(/\./g, (m, i) => "/")  
}

// ----------------

copy(
  [...document.querySelectorAll('li[data-automation-id]')].flatMap((e) => {
    const title = e.querySelector('a:last-child')?.textContent;
    const date = e.parentElement.previousElementSibling?.textContent;
    const parsedDate = date ? parseDate(date) : undefined;

    const checkbox = e.querySelector('input[type="checkbox"]');

    if (checkbox) {
      // Series
      if (!checkbox.checked()) checkbox.click();
      const episodes = [...e.querySelectorAll('ul:last-child li')].map(e2 => e2.textContent);
      return episodes.map(ep => `"${title}\t${ep}";"${parsedDate}"`);
    }
    else if (date && title) {
      // Movie
      return [`"${title}";"${parsedDate}"`];
    }
    return [];
  }).join('\n')
);
