(() => {
  const api = globalThis.browser ?? globalThis.chrome;
  const ASSET_PATH = "assets/specularnet_preprocess_assets.json";

  let assetPromise = null;
  let cachedAssets = null;

  function runtimeUrl(path) {
    if (api?.runtime?.getURL) {
      return api.runtime.getURL(path);
    }
    return path;
  }

  async function loadAssets() {
    if (cachedAssets) {
      return cachedAssets;
    }
    if (!assetPromise) {
      assetPromise = Promise.resolve(globalThis.__SURFPHISH_TEST_ASSET_PAYLOAD)
        .then(async (injectedAssets) => {
          if (injectedAssets) {
            return injectedAssets;
          }
          const response = await fetch(runtimeUrl(ASSET_PATH));
          if (!response.ok) {
            throw new Error(`Failed to load SpecularNet preprocess assets: ${response.status}`);
          }
          return response.json();
        })
        .then((raw) => ({
          vectorSize: Number(raw.vector_size || 32),
          dummyNodeIndex: Number(raw.dummy_node_index || 0),
          knownTags: new Set(Array.isArray(raw.known_tags) ? raw.known_tags : []),
          knownAttrs: new Set(Array.isArray(raw.known_attrs) ? raw.known_attrs : []),
          nodeIndexByName: raw.node_index_by_name || {},
          elemTypeByName: raw.elem_type_by_name || {},
          treeEmbeddings: new Map(Object.entries(raw.tree_embeddings || {})),
          domainEmbeddings: new Map(Object.entries(raw.domain_embeddings || {}))
        }))
        .then((assets) => {
          cachedAssets = assets;
          return assets;
        })
        .catch((error) => {
          assetPromise = null;
          throw error;
        });
    }
    return assetPromise;
  }

  function estimateVisibleTextLength() {
    const text = (document.body?.innerText || document.documentElement?.innerText || "").trim();
    return text.length;
  }

  function buildPageContextSnapshot() {
    return {
      url: window.location.href,
      title: document.title || "",
      lang: document.documentElement.lang || "",
      charset: document.characterSet || "",
      htmlChars: null,
      nodeCount: document.querySelectorAll("*").length,
      linkCount: document.links.length,
      formCount: document.forms.length,
      iframeCount: document.querySelectorAll("iframe").length,
      visibleTextChars: estimateVisibleTextLength(),
      capturedAt: new Date().toISOString()
    };
  }

  function hasOwn(object, key) {
    return Object.prototype.hasOwnProperty.call(object, key);
  }

  function normalizeAttrName(rawName, assets) {
    let value = String(rawName || "").trim().toLowerCase();
    if (value === "title") {
      value = "title_attr";
    } else if (value === "label") {
      value = "label_attr";
    }
    if (!assets.knownAttrs.has(value) && value !== "title_attr" && value !== "label_attr") {
      value = "unknown_attr";
    }
    return value;
  }

  function normalizeTagName(element, assets) {
    let value = String(element?.tagName || "").trim().toLowerCase();
    if (value === "script") {
      value = element.hasAttribute("src") ? "external_script" : "internal_script";
    }
    if (!assets.knownTags.has(value) && !hasOwn(assets.nodeIndexByName, value)) {
      value = "unknown_tag";
    }
    return value;
  }

  function parseDomTree(assets) {
    const nodeFeatures = [];
    const edgeIndex = [[], []];
    const nodeLevels = [];

    function addNode(name, level, isTag = true) {
      const nodeId = nodeFeatures.length;
      nodeFeatures.push({ name, isTag });
      nodeLevels.push(level);
      return nodeId;
    }

    function traverse(node, parentId = null, level = 0) {
      if (node?.nodeType === Node.COMMENT_NODE) {
        const nodeId = addNode("comment", level, true);
        if (parentId !== null) {
          edgeIndex[0].push(parentId);
          edgeIndex[1].push(nodeId);
        }
        return;
      }

      if (node?.nodeType !== Node.ELEMENT_NODE) {
        return;
      }

      const rawTagName = String(node.tagName || "").trim().toLowerCase();
      if (!rawTagName || rawTagName === "style") {
        return;
      }

      const nodeTag = normalizeTagName(node, assets);
      const nodeId = addNode(nodeTag, level, true);
      if (parentId !== null) {
        edgeIndex[0].push(parentId);
        edgeIndex[1].push(nodeId);
      }

      for (const attr of Array.from(node.attributes || [])) {
        const attrName = normalizeAttrName(attr.name, assets);
        const attrNodeId = addNode(attrName, level + 1, false);
        edgeIndex[0].push(nodeId);
        edgeIndex[1].push(attrNodeId);
      }

      for (const child of Array.from(node.childNodes || [])) {
        traverse(child, nodeId, level + 1);
      }
    }

    if (document.documentElement) {
      traverse(document.documentElement, null, 0);
    }
    return { nodeFeatures, edgeIndex, nodeLevels };
  }

  function encodeDomain(sourceUrl, assets) {
    let domainRaw = "";
    try {
      domainRaw = new URL(sourceUrl).host.toLowerCase();
    } catch (error) {
      return { domainRaw: "", domainVectors: [] };
    }
    domainRaw = domainRaw.replaceAll("_", "-");

    const domainVectors = [];
    for (const char of domainRaw) {
      const lookupKey = assets.domainEmbeddings.has(char) ? char : char.toLowerCase();
      const vector = assets.domainEmbeddings.get(lookupKey);
      if (Array.isArray(vector)) {
        domainVectors.push(vector);
      }
    }
    return { domainRaw, domainVectors };
  }

  function buildSortedIndexOrder(levels) {
    return levels
      .map((level, index) => ({ level, index }))
      .sort((left, right) => {
        if (left.level !== right.level) {
          return left.level - right.level;
        }
        return left.index - right.index;
      })
      .map((item) => item.index)
      .reverse();
  }

  function buildFeatureArrays(assets, sourceUrl) {
    const { nodeFeatures, edgeIndex, nodeLevels } = parseDomTree(assets);
    if (nodeFeatures.length <= 10 || edgeIndex[0].length <= 10) {
      return {
        ok: false,
        reason: "DOM has too few nodes or edges for SpecularNet.",
        stats: {
          nodeCountWithoutDummy: nodeFeatures.length,
          edgeCount: edgeIndex[0].length
        }
      };
    }

    const { domainRaw, domainVectors } = encodeDomain(sourceUrl, assets);
    if (!domainVectors.length) {
      return {
        ok: false,
        reason: "Failed to derive usable domain features from URL.",
        stats: {
          nodeCountWithoutDummy: nodeFeatures.length,
          edgeCount: edgeIndex[0].length,
          domainRaw
        }
      };
    }

    const sortedIndices = buildSortedIndexOrder(nodeLevels);
    const nodeFeaturesSorted = sortedIndices.map((index) => nodeFeatures[index]);
    const oldToNew = new Map();
    sortedIndices.forEach((oldIndex, newIndex) => {
      oldToNew.set(oldIndex, nodeLevels.length - 1 - newIndex);
    });

    const edgeIndexSorted = [
      edgeIndex[0].map((index) => oldToNew.get(index)),
      edgeIndex[1].map((index) => oldToNew.get(index))
    ];
    const sortedPairs = edgeIndexSorted[0]
      .map((parent, index) => [parent, edgeIndexSorted[1][index]])
      .sort((left, right) => {
        if (left[1] !== right[1]) {
          return right[1] - left[1];
        }
        return right[0] - left[0];
      });

    const parentSorted = sortedPairs.map((pair) => pair[0]);
    const childSorted = sortedPairs.map((pair) => pair[1]);

    const nodeFeaturesFinal = nodeFeaturesSorted.map(({ name, isTag }) => {
      let resolvedName = name;
      let embedding = assets.treeEmbeddings.get(resolvedName);
      if (!Array.isArray(embedding)) {
        resolvedName = isTag ? "unknown_tag" : "unknown_attr";
        embedding = assets.treeEmbeddings.get(resolvedName);
      }
      if (!Array.isArray(embedding) || !hasOwn(assets.nodeIndexByName, resolvedName) || !hasOwn(assets.elemTypeByName, resolvedName)) {
        throw new Error(`Missing tree embedding metadata for token '${resolvedName}'.`);
      }
      return [
        Number(assets.nodeIndexByName[resolvedName]),
        Number(assets.elemTypeByName[resolvedName]),
        ...embedding.map((value) => Number(value))
      ];
    });

    nodeFeaturesFinal.push([
      Number(assets.dummyNodeIndex),
      12,
      ...Array.from({ length: assets.vectorSize }, () => -1)
    ]);

    let row0 = parentSorted.map((value) => value + 1);
    let row1 = childSorted.map((value) => value + 1);
    row0.push(0);
    row1.push(1);
    [row0, row1] = [row1, row0];

    const maxIndex = nodeFeaturesFinal.length - 1;
    row0 = row0.map((value) => maxIndex - value);
    row1 = row1.map((value) => maxIndex - value);

    return {
      ok: true,
      graphData: {
        nodeFeature: nodeFeaturesFinal,
        edgeIndex: [row0, row1],
        domain: domainVectors.map((vector) => vector.map((value) => Number(value))),
        lenDomain: domainVectors.length
      },
      stats: {
        nodeCountWithoutDummy: nodeFeatures.length,
        nodeCountWithDummy: nodeFeaturesFinal.length,
        edgeCount: row0.length,
        domainRaw,
        domainTokenCount: domainVectors.length,
        maxDomDepth: nodeLevels.length ? Math.max(...nodeLevels) : 0
      }
    };
  }

  async function buildDomFeaturePayload() {
    const sourceUrl = window.location.href;
    const pageContext = buildPageContextSnapshot();
    try {
      const assets = await loadAssets();
      const result = buildFeatureArrays(assets, sourceUrl);
      if (!result.ok) {
        return {
          sourceUrl,
          pageContext,
          preprocessStatus: "graph_unavailable",
          preprocessError: result.reason,
          featureStats: result.stats
        };
      }
      return {
        sourceUrl,
        pageContext,
        preprocessStatus: "ok",
        featureStats: result.stats,
        nodeFeature: result.graphData.nodeFeature,
        edgeIndex: result.graphData.edgeIndex,
        domain: result.graphData.domain,
        lenDomain: result.graphData.lenDomain
      };
    } catch (error) {
      return {
        sourceUrl,
        pageContext,
        preprocessStatus: "unavailable",
        preprocessError: error?.message || String(error)
      };
    }
  }

  globalThis.SurfFishSpecularnetPreprocess = {
    buildDomFeaturePayload,
    loadAssets,
    inspectCurrentDom: async () => {
      const assets = await loadAssets();
      return parseDomTree(assets);
    }
  };
})();

