# Offline Site Downloader

Um sistema robusto e completo para baixar sites da web e torná-los 100% offline, sem nenhuma dependência externa.

## 🚀 Características Principais

- **Download Completo**: Captura todos os recursos (HTML, CSS, JS, imagens, fontes, vídeos)
-- **Anti-Detecção**: Técnicas avançadas para evitar bloqueios (user-agents rotativos, delays aleatórios)
- **Processamento Offline**: Remove trackers, localiza recursos externos, corrige links
- **Extração de Dados Dinâmicos**: Extrai dados de APIs embutidas (window.__NUXT__, etc.)
- **Servidor 100% Offline**: Serve o site sem nenhuma requisição externa
- **Interface Gráfica**: GUI simples e intuitiva para usuários não técnicos
- **Script Mestre**: Orquestra todo o processo com um único comando

## 📋 Requisitos

- Python 3.8+
- Playwright (instalado automaticamente)
- Dependências listadas em `requirements.txt`

## 🛠️ Instalação

1. **Clone ou baixe os arquivos**:
   ```bash
   git clone <repository-url>
   cd offline-site-downloader
   ```

2. **Instale as dependências**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Instale o Playwright**:
   ```bash
   playwright install
   ```

## 🎯 Uso Rápido

### Interface Gráfica (Recomendado para iniciantes)

```bash
python offline_downloader_gui.py
```

1. Digite a URL do site
2. Escolha o diretório de saída
3. Marque as opções desejadas
4. Clique em "Start Download"

### Linha de Comando (Usuários avançados)

**Uso básico**:
```bash
python run_offline_download.py https://example.com
```

**Uso avançado**:
```bash
python run_offline_download.py --deep --full-offline --anti-detection --extract-data --start-server https://example.com
```

## 📚 Scripts Individuais

### 1. Download Aprimorado (`enhanced_recover_site.py`)

Downloader com anti-detecção e captura abrangente:

```bash
python enhanced_recover_site.py [options] <url>

# Exemplos:
python enhanced_recover_site.py --anti-detection --capture-iframes https://example.com
python enhanced_recover_site.py --deep-scan --random-delays --out-dir my_site https://example.com
```

**Principais opções**:
- `--anti-detection`: Habilita técnicas anti-detecção
- `--capture-iframes`: Captura conteúdo de iframes
- `--capture-service-workers`: Captura Service Workers
-- `--random-delays`: Adiciona delays aleatórios entre requisições
-- `--max-depth N`: Profundidade máxima de crawling
- `--skip-media`: Pula arquivos de mídia
- `--skip-fonts`: Pula arquivos de fonte

### 2. Processamento Offline (`enhanced_make_site_offline.py`)

Centralizador para tornar sites 100% offline:

```bash
python enhanced_make_site_offline.py --root SITE_DIR --site-base ORIGINAL_URL [options]

# Exemplos:
python enhanced_make_site_offline.py --root downloaded_site --site-base https://example.com --apply --remove-tracking
python enhanced_make_site_offline.py --root site --site-base https://example.com --download-fonts --download-cdn-libs --verify-patch
```

**Principais opções**:
- `--apply`: Aplica as mudanças (padrão é dry-run)
- `--remove-tracking`: Remove scripts de rastreamento
- `--download-fonts`: Baixa e localiza Google Fonts
- `--download-cdn-libs`: Baixa bibliotecas de CDNs comuns
- `--remove-comments`: Remove comentários HTML/CSS/JS
- `--remove-dead-links`: Remove links para arquivos inexistentes
- `--verify-patch`: Verifica se as correções foram eficazes
- `--deep-scan`: Escaneia todos os tipos de arquivo

### 3. Extração de Dados (`enhanced_build_story_cache.py`)

Extrator flexível de dados dinâmicos:

```bash
python enhanced_build_story_cache.py --root DOWNLOADED_SITE_DIR [options]

# Exemplos:
python enhanced_build_story_cache.py --root site --payload-var "window.__NUXT__" --story-key "full_slug"
python enhanced_build_story_cache.py --root site --payload-var "__INITIAL_STATE__" --story-key "id" --extract-all
```

**Principais opções**:
- `--payload-var VAR`: Variável global a extrair (padrão: window.__NUXT__)
- `--story-key KEY`: Chave que identifica itens (padrão: full_slug)
- `--cache-dir DIR`: Diretório de cache (padrão: api_cache)
- `--fallback-playwright`: Usa Playwright como fallback
- `--deep-extraction`: Extração profunda de objetos aninhados
- `--extract-all`: Extrai todos os objetos, não apenas os com story-key
- `--format FORMAT`: Formato de saída (json, yaml, csv)

### 4. Servidor Offline (`local_server_offline.py`)

Servidor 100% offline sem proxy externo:

```bash
python local_server_offline.py --root SITE_DIR [options]

# Exemplos:
python local_server_offline.py --root offline_site --port 8000 --spa-mode
python local_server_offline.py --root site --cache-dir api_cache --proxy-prefix /api/ --enable-cors
```

**Principais opções**:
- `--port PORT`: Porta do servidor (padrão: 8000)
- `--host HOST`: Host para bind (padrão: 0.0.0.0)
- `--cache-dir DIR`: Diretório de cache para APIs
- `--proxy-prefix PREFIX`: Prefixo de URL para mapear cache
- `--spa-mode`: Modo SPA (serve index.html para rotas desconhecidas)
- `--enable-cors`: Habilita headers CORS
- `--log-requests`: Registra todas as requisições

## 🔧 Configuração Avançada

### Arquivo de Configuração

Crie um arquivo JSON para configurações complexas:

```json
{
  "deep_download": true,
  "anti_detection": true,
  "full_offline": true,
  "extract_data": true,
  "start_server": true,
  "server_port": 8080,
  "max_depth": 15,
  "timeout": 60,
  "workers": 8,
  "payload_var": "window.__NUXT__",
  "story_key": "full_slug",
  "cache_dir": "api_cache"
}
```

Use com:
```bash
python run_offline_download.py --config config.json https://example.com
```

### User Agents Personalizados

Crie um arquivo `user_agents.txt` com um user agent por linha:

```
Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36...
Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36...
```

Use com:
```bash
python enhanced_recover_site.py --user-agent user_agents.txt https://example.com
```

## 📊 Relatórios e Logs

O sistema gera vários relatórios detalhados:

- **Relatório de Download**: `recovery_summary.json`
- **Relatório Offline**: `offline_report.json`
- **Relatório de Extração**: `extraction_report.json`
- **Relatório Final**: `reports/final_report.json`

### Exemplo de Relatório Offline

```json
{
  "timestamp": "2024-01-15T10:30:00",
  "site_base": "https://example.com",
  "total_dependencies": 25,
  "dependencies_by_type": {
    "tracker": 5,
    "cdn": 8,
    "font": 3,
    "api": 2,
    "image": 7
  },
  "dependencies_by_severity": {
    "critical": 7,
    "warning": 12,
    "info": 6
  },
  "changes_applied": {
    "absolute_urls": 15,
    "tracking_removed": 5,
    "fonts_localized": 3,
    "cdn_localized": 8
  }
}
```

## 🚨 Solução de Problemas

### Problemas Comuns

1. **Playwright não instalado**:
   ```bash
   playwright install
   ```

2. **Permissões de arquivo**:
   ```bash
   chmod +x *.py
   ```

3. **Dependências faltando**:
   ```bash
   pip install --upgrade -r requirements.txt
   ```

4. **Sites com JavaScript complexo**:
   - Use `--deep` para captura mais abrangente
   - Use `--capture-iframes` para iframes
   - Use `--fallback-playwright` na extração

5. **Sites com proteção anti-bot**:
   - Use `--anti-detection`
   - Use `--random-delays`
   - Configure user agents personalizados

### Logs Detalhados

Para debug, use logs detalhados:

```bash
python run_offline_download.py --log detailed.log https://example.com
```

### Checkpoint e Resume

O sistema suporta checkpoint automático:

```bash
python run_offline_download.py --resume https://example.com
```

## 📁 Estrutura de Saída

```
offline_site/
├── downloaded/          # Site baixado original
├── processed/           # Site processado para offline
├── api_cache/          # Cache de dados dinâmicos
├── reports/            # Relatórios detalhados
├── checkpoint.json     # Checkpoint para resume
└── process.log         # Log do processo
```

## 🔒 Considerações de Segurança

- **Rate limiting**: O sistema inclui delays automáticos
- **User agents**: Use user agents realistas
- **Termos de uso**: Respeite os termos de uso dos sites

## 🤝 Contribuição

1. Fork o projeto
2. Crie uma branch para sua feature
3. Commit suas mudanças
4. Push para a branch
5. Abra um Pull Request

## 📄 Licença

Este projeto está sob a licença MIT. Veja o arquivo `LICENSE` para detalhes.

## 🆘 Suporte

- **Issues**: Abra uma issue no GitHub
- **Documentação**: Consulte este README
- **Exemplos**: Veja a pasta `examples/`

## 🎯 Roadmap

- [ ] Suporte a mais formatos de saída
- [ ] Integração com Docker
- [ ] API REST para controle remoto
- [ ] Suporte a sites com autenticação
- [ ] Compressão automática de arquivos
- [ ] Interface web para gerenciamento

---

**Desenvolvido com ❤️ para preservar a web offline**
