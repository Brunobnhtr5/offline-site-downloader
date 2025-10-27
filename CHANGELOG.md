# Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.

## [2.0.0] - 2024-01-15

### 🚀 Adicionado

#### Sistema Aprimorado de Download (`enhanced_recover_site.py`)
- **Anti-detecção avançada**: User-agents rotativos, delays aleatórios, respeito ao robots.txt
- **Captura abrangente**: JavaScript carregado dinamicamente, CSS imports, Service Workers
- **Retentativas inteligentes**: Múltiplas estratégias de fallback (aiohttp, Selenium, Playwright)
- **Configuração flexível**: Filtros por extensão, tamanho máximo, organização por tipo
- **Checkpointing robusto**: Sistema de checkpoint para retomar downloads interrompidos
- **Logging detalhado**: Logs estruturados com diferentes níveis de verbosidade

#### Processamento Offline Centralizado (`enhanced_make_site_offline.py`)
- **Análise detalhada**: Relatórios categorizados de dependências externas
- **Patching genérico**: Substituição confiável de URLs absolutas por relativas
- **Remoção de trackers**: Detecção expandida de scripts de análise e marketing
- **Download automático**: Localização automática de fontes Google e bibliotecas CDN
- **Limpeza inteligente**: Remoção de comentários e links mortos
- **Verificação pós-patch**: Confirmação de eficácia das correções

#### Extração de Dados Flexível (`enhanced_build_story_cache.py`)
- **Configurabilidade total**: Variáveis globais, chaves de item e diretórios customizáveis
- **Parsing robusto**: Múltiplas estratégias de parsing JSON com fallbacks
- **Fallback Playwright**: Extração dinâmica quando análise estática falha
- **Múltiplos formatos**: Suporte a JSON, YAML e CSV
- **Extração profunda**: Capacidade de extrair objetos aninhados complexos

#### Servidor 100% Offline (`local_server_offline.py`)
- **Zero dependências externas**: Sem proxy online ou requisições externas
- **Mapeamento de cache**: Interceptação de APIs com mapeamento para arquivos locais
- **Tipos MIME corretos**: Content-Type apropriado para todos os arquivos
- **Modo SPA**: Suporte a Single Page Applications
- **Estatísticas detalhadas**: Métricas de uso e performance
- **CORS opcional**: Headers CORS configuráveis

#### Script Mestre (`run_offline_download.py`)
- **Orquestração completa**: Coordenação de todo o processo com um comando
- **Configuração por arquivo**: Suporte a arquivos JSON de configuração
- **Sistema de checkpoint**: Retomada de processos interrompidos
- **Relatórios integrados**: Geração automática de relatórios detalhados
- **Flags inteligentes**: Auto-ativação de recursos baseada em flags

#### Interface Gráfica (`offline_downloader_gui.py`)
- **Interface intuitiva**: GUI simples para usuários não técnicos
- **Progresso em tempo real**: Barra de progresso e logs em tempo real
- **Controle de servidor**: Iniciar/parar servidor e abrir no navegador
- **Configuração visual**: Checkboxes para todas as opções principais
- **Integração completa**: Acesso a todas as funcionalidades do sistema

### 🔧 Melhorado

- **Compatibilidade**: Suporte aprimorado para diferentes tipos de sites
- **Performance**: Downloads paralelos e otimizações de memória
- **Robustez**: Melhor tratamento de erros e recuperação de falhas
- **Flexibilidade**: Configuração granular de todos os aspectos do processo
- **Usabilidade**: Interface mais intuitiva e documentação completa

### 📚 Documentação

- **README.md completo**: Guia detalhado de instalação e uso
- **requirements.txt**: Dependências organizadas e versionadas
- **config_example.json**: Arquivo de configuração de exemplo
- **user_agents.txt**: Lista de user agents realistas
- **example_usage.py**: Scripts de exemplo para diferentes cenários
- **LICENSE**: Licença MIT para uso livre

### 🐛 Corrigido

- **Parsing JSON**: Melhor tratamento de JavaScript "sujo" e JSON malformado
- **Download de mídia**: Correção de problemas com arquivos grandes
- **Links relativos**: Conversão mais confiável de URLs absolutas
- **Cache de APIs**: Mapeamento mais robusto de endpoints para arquivos
- **Compatibilidade de caminhos**: Melhor suporte a diferentes sistemas operacionais

### ⚠️ Breaking Changes

- **Nomes de scripts**: Scripts originais foram aprimorados com prefixo "enhanced_"
- **Estrutura de saída**: Nova organização de diretórios (downloaded/, processed/, api_cache/)
- **Configuração**: Sistema de configuração mais robusto com validação
- **APIs**: Algumas APIs internas foram refatoradas para melhor modularidade

## [1.0.0] - 2024-01-01

### 🎉 Lançamento Inicial

- Sistema básico de download de sites
- Processamento offline simples
- Servidor local com proxy
- Extração básica de dados dinâmicos
- Scripts individuais para cada funcionalidade

---

**Nota**: Este changelog segue o formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/).
