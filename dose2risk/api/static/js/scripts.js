document.addEventListener('DOMContentLoaded', () => {
    const themeToggle = document.getElementById('theme-toggle');
    const langBtn = document.getElementById('lang-btn');
    const langDropdown = document.getElementById('lang-dropdown');
    const body = document.body;

    // Função para aplicar o tema e o ícone corretos
    const applyTheme = (theme) => {
        if (theme === 'light') {
            body.classList.add('light-mode');
            themeToggle.innerHTML = '<i data-lucide="sun"></i>';
        } else {
            body.classList.remove('light-mode');
            themeToggle.innerHTML = '<i data-lucide="moon"></i>';
        }
        
        // Re-inicializa os ícones do Lucide após a mudança de estado
        if (window.lucide) {
            window.lucide.createIcons();
        }
    };

    // Carregar tema salvo ou usar o padrão (escuro)
    const currentTheme = localStorage.getItem('theme') || 'dark';
    applyTheme(currentTheme);

    // Evento de clique para alternar o tema
    themeToggle.addEventListener('click', () => {
        const newTheme = body.classList.contains('light-mode') ? 'dark' : 'light';
        localStorage.setItem('theme', newTheme);
        applyTheme(newTheme);
    });

    // Dropdown de idioma
    langBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        langDropdown.classList.toggle('show');
    });

    // Fechar dropdown ao clicar fora
    document.addEventListener('click', (e) => {
        if (!langBtn.contains(e.target) && !langDropdown.contains(e.target)) {
            langDropdown.classList.remove('show');
        }
    });
});
