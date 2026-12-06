import logging
import time
from typing import Any
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, START, END

from agent.parser import parse_response
from agent.prompt import build_fix_prompt, build_scaffolding_prompt, build_stem_prompt
from agent.state import CodegenState
from utils.archive import sanitize_gradle_name
from utils.stem import _normalize_diagram, identify_stems, order_stems

logger = logging.getLogger(__name__)

MAX_BUILD_RETRIES = 3


def invoke_model_safely(model: Any, prompt: str, max_attempts: int = 5) -> Any:
    for attempt in range(max_attempts):
        try:
            return model.invoke(prompt)
        except Exception as e:
            err_str = str(e)
            is_transient = any(code in err_str for code in ('503', 'UNAVAILABLE', '429', 'RESOURCE_EXHAUSTED'))
            if is_transient and attempt < max_attempts - 1:
                wait_sec = (2 ** attempt) + 1
                time.sleep(wait_sec)
                continue
            raise



def _get_configurable(config: RunnableConfig | None) -> dict[str, Any]:
    if not config:
        return {}
    if isinstance(config, dict):
        return config.get('configurable', config)
    return getattr(config, 'configurable', {})


def init_stems(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    diagram = state.get('diagram', {})
    stems = identify_stems(diagram)
    stem_order = order_stems(stems)

    return {
        'stems': stems,
        'stem_order': stem_order,
        'completed_stems': [],
        'current_stem_index': 0,
        'generated_files': {},
        'build_retry_count': 0,
        'build_errors': [],
        'archive_bytes': None,
        'is_success': False,
    }


def create_sandbox(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _get_configurable(config)
    sb_manager = cfg.get('sb_manager')
    if not sb_manager:
        raise ValueError('sb_manager not provided in config')

    session_id = sb_manager.create_session()
    return {
        'session_id': session_id,
    }


def scaffold_project(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _get_configurable(config)
    sb_manager = cfg.get('sb_manager')
    model = cfg.get('llm')

    diagram = state.get('diagram', {})
    project_name = 'Project'
    if isinstance(diagram, dict):
        project_name = diagram.get('name', 'Project')
    elif hasattr(diagram, 'name'):
        project_name = getattr(diagram, 'name', 'Project')

    scaffold_prompt = build_scaffolding_prompt(project_name)
    scaffold_files: list[dict[str, str]] = []

    if model:
        try:
            response = invoke_model_safely(model, scaffold_prompt)
            scaffold_files = parse_response(response)
        except Exception:
            scaffold_files = []

    # Safe fallback if LLM omitted or failed scaffolding
    if not scaffold_files:
        clean_name = sanitize_gradle_name(project_name)
        scaffold_files = [
            {
                'path': 'settings.gradle',
                'content': f"rootProject.name = '{clean_name}'\n",
            },
            {
                'path': 'build.gradle',
                'content': (
                    "plugins {\n"
                    "    id 'java'\n"
                    "}\n\n"
                    "group = 'com.example'\n"
                    "version = '0.0.1-SNAPSHOT'\n\n"
                    "repositories {\n"
                    "    mavenCentral()\n"
                    "}\n\n"
                    "java {\n"
                    "    toolchain {\n"
                    "        languageVersion = JavaLanguageVersion.of(21)\n"
                    "    }\n"
                    "}\n"
                ),
            },
        ]

    new_files = dict(state.get('generated_files', {}))
    for f in scaffold_files:
        sb_manager.write_file(state['session_id'], f['path'], f['content'])
        new_files[f['path']] = f['content']

    return {
        'generated_files': new_files,
    }


def generate_stem(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _get_configurable(config)
    sb_manager = cfg.get('sb_manager')
    model = cfg.get('llm')

    current_idx = state.get('current_stem_index', 0)
    stem_order = state.get('stem_order', [])

    if current_idx >= len(stem_order):
        return {}

    current_stem_id = stem_order[current_idx]
    component_ids = set(state['stems'].get(current_stem_id, []))

    all_components, _ = _normalize_diagram(state.get('diagram', {}))
    stem_components = [c for c in all_components if str(c.get('id')) in component_ids]
    other_components = [c for c in all_components if str(c.get('id')) not in component_ids]

    prompt = build_stem_prompt(
        stem_components=stem_components,
        other_components=other_components,
        stem_id=current_idx,
        total_stems=len(stem_order),
    )

    if model:
        response = invoke_model_safely(model, prompt)
        files = parse_response(response)
    else:
        # Fallback for testing without LLM
        files = []
        for c in stem_components:
            c_name = c.get('name', 'Service')
            files.append({
                'path': f'src/main/java/com/example/{c_name}.java',
                'content': f'package com.example;\n\npublic class {c_name} {{\n}}\n',
            })

    new_files = dict(state.get('generated_files', {}))
    for f in files:
        sb_manager.write_file(state['session_id'], f['path'], f['content'])
        new_files[f['path']] = f['content']

    return {
        'completed_stems': state.get('completed_stems', []) + [current_stem_id],
        'current_stem_index': current_idx + 1,
        'generated_files': new_files,
    }


def check_stems(state: CodegenState) -> str:
    current_idx = state.get('current_stem_index', 0)
    stem_order = state.get('stem_order', [])

    if current_idx < len(stem_order):
        return 'more_stems'
    return 'stems_done'


def run_project(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _get_configurable(config)
    sb_manager = cfg.get('sb_manager')
    java_config = cfg.get('java_config', {})
    build_cmd = java_config.get('build', 'gradle build')

    exit_code, output = sb_manager.execute(state['session_id'], build_cmd)

    if exit_code != 0:
        return {
            'build_errors': state.get('build_errors', []) + [output],
            'build_retry_count': state.get('build_retry_count', 0) + 1,
            'is_success': False,
        }

    return {
        'is_success': True,
    }


def check_errors(state: CodegenState) -> str:
    if state.get('is_success'):
        return 'build_passed'

    if state.get('build_retry_count', 0) >= MAX_BUILD_RETRIES:
        return 'build_failed'

    return 'retry_build'


def fix_errors(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _get_configurable(config)
    sb_manager = cfg.get('sb_manager')
    model = cfg.get('llm')

    latest_error = state.get('build_errors', ['Unknown compiler error'])[-1]
    all_components, _ = _normalize_diagram(state.get('diagram', {}))

    prompt = build_fix_prompt(latest_error, all_components)

    if model:
        try:
            response = invoke_model_safely(model, prompt)
            files = parse_response(response)
        except Exception:
            files = []
    else:
        files = []

    new_files = dict(state.get('generated_files', {}))
    for f in files:
        sb_manager.write_file(state['session_id'], f['path'], f['content'])
        new_files[f['path']] = f['content']

    return {
        'generated_files': new_files,
    }


def compress_project(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _get_configurable(config)
    sb_manager = cfg.get('sb_manager')
    java_config = cfg.get('java_config', {})
    compress_cmd = java_config.get('compress', 'tar -czf /tmp/project.tar.gz -C /app .')
    existing_errors = list(state.get('build_errors', []))

    try:
        exit_code, output = sb_manager.execute(state['session_id'], compress_cmd)
    except Exception as exc:
        logger.exception('Project compression command raised unexpectedly')
        return {
            'archive_bytes': None,
            'build_errors': existing_errors + [f'Failed to compress project: {exc}'],
        }

    if exit_code != 0:
        logger.error('Project compression command exited with code %s: %s', exit_code, output)
        detail = f': {output.strip()}' if output and output.strip() else ''
        return {
            'archive_bytes': None,
            'build_errors': existing_errors + [f'Failed to compress project (exit code {exit_code}){detail}'],
        }

    try:
        archive_bytes = sb_manager.get_archive(state['session_id'], '/tmp/project.tar.gz')
    except Exception as exc:
        logger.exception('Failed to retrieve compressed project archive from sandbox')
        return {
            'archive_bytes': None,
            'build_errors': existing_errors + [f'Failed to retrieve generated project archive: {exc}'],
        }

    if not archive_bytes:
        logger.error('Extracted project archive is empty for session %s', state.get('session_id'))
        return {
            'archive_bytes': None,
            'build_errors': existing_errors + ['Generated project archive is empty'],
        }

    return {
        'archive_bytes': archive_bytes,
    }


def remove_sandbox(state: CodegenState, config: RunnableConfig | None = None) -> dict[str, Any]:
    cfg = _get_configurable(config)
    sb_manager = cfg.get('sb_manager')
    if sb_manager and state.get('session_id'):
        sb_manager.destroy(state['session_id'])

    return {
        'session_id': '',
    }


def build_codegen_graph():
    code_graph = StateGraph(CodegenState)

    code_graph.add_node('init_stems', init_stems)
    code_graph.add_node('create_sandbox', create_sandbox)
    code_graph.add_node('scaffold_project', scaffold_project)
    code_graph.add_node('generate_stem', generate_stem)
    code_graph.add_node('run_project', run_project)
    code_graph.add_node('fix_errors', fix_errors)
    code_graph.add_node('compress_project', compress_project)
    code_graph.add_node('remove_sandbox', remove_sandbox)

    code_graph.add_edge(START, 'init_stems')
    code_graph.add_edge('init_stems', 'create_sandbox')
    code_graph.add_edge('create_sandbox', 'scaffold_project')
    code_graph.add_edge('scaffold_project', 'generate_stem')

    code_graph.add_conditional_edges(
        'generate_stem',
        check_stems,
        {
            'more_stems': 'generate_stem',
            'stems_done': 'run_project',
        },
    )

    code_graph.add_conditional_edges(
        'run_project',
        check_errors,
        {
            'build_passed': 'compress_project',
            'retry_build': 'fix_errors',
            'build_failed': 'remove_sandbox',
        },
    )

    code_graph.add_edge('fix_errors', 'run_project')
    code_graph.add_edge('compress_project', 'remove_sandbox')
    code_graph.add_edge('remove_sandbox', END)

    return code_graph.compile()
