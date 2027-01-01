// Use Arabic for native constraints, without replacing form-specific errors.
(() => {
  const messages = new WeakMap();
  function clear(field) {
    if (!messages.has(field)) return;
    if (field.validationMessage === messages.get(field)) field.setCustomValidity('');
    messages.delete(field);
  }
  document.addEventListener('invalid', event => {
    const field = event.target, v = field.validity;
    if (!v || v.customError) return;
    let message;
    if (v.valueMissing) message = field.type === 'file' ? 'اختر ملفًا للمتابعة.' : 'أكمل هذا الحقل للمتابعة.';
    else if (v.typeMismatch && field.type === 'email') message = 'أدخل عنوان البريد الإلكتروني كاملًا مع علامة @ واسم النطاق.';
    else if (v.rangeUnderflow) message = 'الحد الأدنى هو ' + field.min + '. أدخل قيمة أكبر أو مساوية له.';
    else if (v.rangeOverflow) message = 'الحد الأعلى هو ' + field.max + '. أدخل قيمة أصغر أو مساوية له.';
    else if (v.badInput || v.stepMismatch) message = 'راجع الرقم وأدخل قيمة ضمن النطاق المسموح.';
    if (!message) return;
    field.setCustomValidity(message);
    messages.set(field, message);
  }, true);
  for (const type of ['input', 'change']) {
    document.addEventListener(type, event => clear(event.target), true);
  }
  document.addEventListener('reset', event => {
    for (const field of event.target.elements) clear(field);
  });
  document.querySelector('.ac-invalid [aria-invalid=true]')?.focus();
})();
