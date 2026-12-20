// Native validation messages otherwise follow the browser's language.
(() => {
  const customized = new WeakSet();
  document.addEventListener('invalid', event => {
    const input = event.target;
    const state = input.validity;
    if (!state || state.customError) return;
    let message = 'सही मान भरें।';
    if (state.badInput) message = 'सही संख्या भरें।';
    else if (state.valueMissing) message = input.tagName === 'SELECT' ? 'विकल्प चुनें।' : 'यह जानकारी भरना ज़रूरी है।';
    else if (state.typeMismatch && input.type === 'email') message = 'सही ईमेल पता भरें।';
    else if (state.rangeUnderflow) message = 'मान कम से कम ' + input.min + ' होना चाहिए।';
    else if (state.rangeOverflow) message = 'मान अधिकतम ' + input.max + ' होना चाहिए।';
    else if (state.stepMismatch) message = 'कृपया सही अंतराल में मान भरें।';
    input.setCustomValidity(message);
    customized.add(input);
  }, true);
  document.addEventListener('input', event => {
    if (customized.delete(event.target)) event.target.setCustomValidity('');
  }, true);
})();
