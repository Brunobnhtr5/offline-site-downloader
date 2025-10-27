# 🚀 INSTALAÇÃO DE DEPENDÊNCIAS - OFFLINE DOWNLOADER

## 📋 Problema Identificado
O servidor estava apresentando tela preta porque as dependências `aiohttp` e `aiofiles` não estavam instaladas.

## 🔧 Soluções Disponíveis

### Opção 1: Instalação Automática (Recomendada)
```bash
# Execute o script Python completo
python install_all_dependencies.py
```

### Opção 2: Instalação Rápida (Windows)
```bash
# Execute o arquivo batch
install_dependencies.bat
```

### Opção 3: Instalação Manual via pip
```bash
# Instalar dependências essenciais
pip install requests aiohttp aiofiles beautifulsoup4 lxml flask tqdm colorama pillow psutil loguru rich httpx

# OU instalar via requirements.txt
pip install -r requirements.txt
```

### Opção 4: Instalação Individual
```bash
# Apenas as dependências críticas que estavam faltando
pip install aiohttp aiofiles
```

## 📦 Dependências Instaladas

### Bibliotecas Essenciais
- `requests` - Requisições HTTP
- `aiohttp` - Requisições HTTP assíncronas ⚠️ **CRÍTICA**
- `aiofiles` - Manipulação de arquivos assíncrona ⚠️ **CRÍTICA**
- `beautifulsoup4` - Parser HTML
- `lxml` - Parser XML/HTML
- `flask` - Framework web

### Bibliotecas de Suporte
- `tqdm` - Barras de progresso
- `colorama` - Cores no terminal
- `pillow` - Processamento de imagens
- `psutil` - Informações do sistema
- `loguru` - Sistema de logging
- `rich` - Interface rica no terminal
- `httpx` - Cliente HTTP moderno

## ✅ Verificação da Instalação

Após a instalação, teste se tudo está funcionando:

```bash
# Testar importação das bibliotecas críticas
python -c "import aiohttp, aiofiles; print('✅ Dependências OK')"
```

## 🚀 Executando o Servidor

Após instalar as dependências:

```bash
# Executar o servidor
python fix_dynamic_site.py --root downloaded_site/downloaded --cache-dir downloaded_site/api_cache --site-base https://kprverse.com/ --port 8000
```

## 🌐 Acessando o Site

1. Abra o navegador
2. Acesse: `http://localhost:8000`
3. O site deve carregar corretamente (sem tela preta)

## 🔍 Diagnóstico de Problemas

### Erro: "ModuleNotFoundError: No module named 'aiofiles'"
**Solução:** Execute `pip install aiofiles aiohttp`

### Erro: "ModuleNotFoundError: No module named 'aiohttp'"
**Solução:** Execute `pip install aiohttp`

### Servidor não inicia
**Solução:** 
1. Verifique se a porta 8000 está livre: `netstat -an | findstr :8000`
2. Instale as dependências: `pip install -r requirements.txt`
3. Execute novamente o servidor

### Site carrega mas fica tela preta
**Solução:**
1. Verifique o console do navegador (F12) para erros JavaScript
2. Verifique se os arquivos `_nuxt/*.js` estão sendo servidos
3. Verifique se o cache de API está funcionando

## 📁 Estrutura de Arquivos

```
projeto/
├── install_all_dependencies.py    # Script completo de instalação
├── install_dependencies.bat       # Script rápido para Windows
├── requirements.txt               # Lista de dependências
├── README_INSTALL.md             # Este arquivo
├── downloaded_site/
│   ├── downloaded/               # Site baixado
│   └── api_cache/               # Cache da API
└── scripts de servidor...
```

## 🆘 Suporte

Se ainda houver problemas:

1. **Verifique a versão do Python:**
   ```bash
   python --version
   ```
   Deve ser Python 3.7 ou superior.

2. **Atualize o pip:**
   ```bash
   python -m pip install --upgrade pip
   ```

3. **Instale em ambiente virtual (recomendado):**
   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows
   pip install -r requirements.txt
   ```

4. **Verifique permissões:** Execute o terminal como administrador se necessário.

---

## 🎯 Resumo da Solução

**Problema:** Tela preta no site offline
**Causa:** Dependências `aiohttp` e `aiofiles` não instaladas
**Solução:** Instalar dependências com `pip install aiohttp aiofiles`
**Resultado:** Site funciona corretamente em `http://localhost:8000`
