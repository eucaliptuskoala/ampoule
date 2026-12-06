from typing import Any


def _normalize_diagram(diagram: Any) -> tuple[list[dict], list[dict]]:
    if hasattr(diagram, 'model_dump'):
        dumped = diagram.model_dump(by_alias=True)
        raw_components = dumped.get('components', [])
        raw_edges = dumped.get('edges', dumped.get('relations', []))
    elif isinstance(diagram, dict):
        raw_components = diagram.get('components', [])
        raw_edges = diagram.get('edges', diagram.get('relations', []))
    else:
        raw_components = getattr(diagram, 'components', [])
        raw_edges = getattr(diagram, 'edges', getattr(diagram, 'relations', []))

    components = []
    for c in raw_components:
        if hasattr(c, 'model_dump'):
            components.append(c.model_dump(by_alias=True))
        elif isinstance(c, dict):
            components.append(c)
        else:
            components.append({
                'id': str(getattr(c, 'id')),
                'name': getattr(c, 'name', str(getattr(c, 'id'))),
                'componentType': getattr(c, 'component_type', getattr(c, 'componentType', None)),
                'comment': getattr(c, 'comment', None),
                'rows': getattr(c, 'rows', []),
            })

    edges = []
    for e in raw_edges:
        edge_data = e.model_dump(by_alias=True) if hasattr(e, 'model_dump') else e
        if isinstance(edge_data, dict):
            from_id = (
                edge_data.get('fromComponentId')
                or edge_data.get('from_component_id')
                or edge_data.get('source')
                or edge_data.get('component_from')
            )
            to_id = (
                edge_data.get('toComponentId')
                or edge_data.get('to_component_id')
                or edge_data.get('target')
                or edge_data.get('component_to')
            )
            edges.append({
                'fromComponentId': str(from_id),
                'toComponentId': str(to_id),
            })
        else:
            from_id = getattr(
                edge_data,
                'from_component_id',
                getattr(edge_data, 'fromComponentId', getattr(edge_data, 'component_from', getattr(edge_data, 'source', None))),
            )
            to_id = getattr(
                edge_data,
                'to_component_id',
                getattr(edge_data, 'toComponentId', getattr(edge_data, 'component_to', getattr(edge_data, 'target', None))),
            )
            edges.append({
                'fromComponentId': str(from_id),
                'toComponentId': str(to_id),
            })

    return components, edges


def identify_stems(diagram: Any) -> dict[int, list[str]]:
    components, edges = _normalize_diagram(diagram)

    if not components:
        return {}

    graph: dict[str, list[str]] = {}
    for c in components:
        cid = str(c.get('id'))
        graph[cid] = []

    for e in edges:
        a = str(e.get('fromComponentId'))
        b = str(e.get('toComponentId'))

        if a in graph and b in graph and a != b:
            if b not in graph[a]:
                graph[a].append(b)
            if a not in graph[b]:
                graph[b].append(a)

    discovered: set[str] = set()
    stems: dict[int, list[str]] = {}
    stem_id = 0

    for c in components:
        cid = str(c.get('id'))
        if cid in discovered:
            continue

        stems[stem_id] = [cid]
        queue: list[str] = [cid]
        discovered.add(cid)

        while queue:
            current_node = queue.pop(0)

            for neighbor in graph.get(current_node, []):
                if neighbor not in discovered:
                    discovered.add(neighbor)
                    queue.append(neighbor)
                    stems[stem_id].append(neighbor)

        stem_id += 1

    return stems


def order_stems(stems: dict[int, list[str]]) -> list[int]:
    if not stems:
        return []

    return sorted(stems.keys(), key=lambda sid: (len(stems[sid]), min(stems[sid])))
