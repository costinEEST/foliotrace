<script lang="ts">
  // The single place EPUB content becomes DOM. It renders the checked block
  // shapes from epub-content.ts with fixed elements and text nodes only:
  // no {@html}, no book ids, no book styles, and only URLs built here.
  import {
    anchorId,
    headingTag,
    resourceUrl,
    runText,
    type Block,
    type EpubLocation,
    type LinkTarget,
    type Run,
    type TextRun,
  } from './epub-content';

  let { bookId, content, linkHref, onnavigate }: {
    bookId: string;
    content: EpubLocation;
    /** The app URL of a location and block, for links that open elsewhere. */
    linkHref: (target: LinkTarget) => string;
    /** Called for a plain click on an internal link. */
    onnavigate: (target: LinkTarget) => void;
  } = $props();

  function follow(event: MouseEvent, target: LinkTarget) {
    // Let modified clicks open a new tab at the link's own URL.
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    onnavigate(target);
  }
</script>

<div class="epub-content">
  {#each content.blocks as block, index (index)}
    {@render blockView(block, anchorId(content.location, content.blockIndices[index]), index < 2)}
  {/each}
</div>

{#snippet blockView(block: Block, id: string | undefined, early: boolean)}
  {#if block.type === 'heading'}
    <svelte:element this={headingTag(block.level)} {id} class="epub-h{block.level}">{@render runsView(block.content, early)}</svelte:element>
  {:else if block.type === 'paragraph'}
    <p {id}>{@render runsView(block.content, early)}</p>
  {:else if block.type === 'code'}
    <!-- Focusable so a keyboard can scroll long lines. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <pre {id} tabindex="0"><code>{block.text}</code></pre>
  {:else if block.type === 'list'}
    {#if block.labels}
      <ul {id} class="epub-labelled">
        {#each block.items as item, number (number)}
          <li><span class="epub-label">{block.labels[number]}</span><div>{#each item as child, childIndex (childIndex)}{@render blockView(child, undefined, false)}{/each}</div></li>
        {/each}
      </ul>
    {:else if block.ordered}
      <ol {id} start={block.start}>
        {#each block.items as item, number (number)}
          <li>{#each item as child, childIndex (childIndex)}{@render blockView(child, undefined, false)}{/each}</li>
        {/each}
      </ol>
    {:else}
      <ul {id}>
        {#each block.items as item, number (number)}
          <li>{#each item as child, childIndex (childIndex)}{@render blockView(child, undefined, false)}{/each}</li>
        {/each}
      </ul>
    {/if}
  {:else if block.type === 'quote'}
    <blockquote {id}>{#each block.blocks as child, childIndex (childIndex)}{@render blockView(child, undefined, false)}{/each}</blockquote>
  {:else if block.type === 'table'}
    <!-- A named, focusable region so wide tables scroll by keyboard too. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div {id} class="epub-table" tabindex="0" role="region"
      aria-label={(block.caption && runText(block.caption).trim()) || 'Table'}>
      <table>
        {#if block.caption}<caption>{@render runsView(block.caption, early)}</caption>{/if}
        <tbody>
          {#each block.rows as row, rowIndex (rowIndex)}
            <tr>
              {#each row as cell, cellIndex (cellIndex)}
                {#if cell.header}<th>{@render runsView(cell.content, early)}</th>{:else}<td>{@render runsView(cell.content, early)}</td>{/if}
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {:else if block.type === 'figure'}
    <figure {id}>
      {#each block.blocks as child, childIndex (childIndex)}{@render blockView(child, undefined, early)}{/each}
      {#if block.caption}<figcaption>{@render runsView(block.caption, early)}</figcaption>{/if}
    </figure>
  {:else if block.type === 'image'}
    {@render imageView(block.resource, block.alt, id, early, 'epub-image')}
  {:else if block.type === 'rule'}
    <hr {id} />
  {/if}
{/snippet}

{#snippet imageView(resource: string, alt: string, id: string | undefined, early: boolean, className: string)}
  {@const size = content.resources[resource]}
  <img {id} class={className} src={resourceUrl(bookId, resource)} {alt}
    width={size?.width} height={size?.height}
    loading={early ? 'eager' : 'lazy'} decoding="async" />
{/snippet}

<!-- Runs are written on one line: template whitespace would add spaces.
     A link around spaces only would be an empty link, so it stays text. -->
{#snippet runsView(runs: Run[], early: boolean)}{#each runs as run, index (index)}{#if 'break' in run}<br />{:else if 'image' in run}{@render imageView(run.image, run.alt, undefined, early, 'epub-inline-image')}{:else if run.link && run.text.trim()}{@const target = run.link}<a href={linkHref(target)} onclick={(event) => follow(event, target)}>{@render marked(run, 0)}</a>{:else if run.url && run.text.trim()}<a href={run.url} target="_blank" rel="noopener noreferrer nofollow">{@render marked(run, 0)}</a>{:else}{@render marked(run, 0)}{/if}{/each}{/snippet}

{#snippet marked(run: TextRun, index: number)}{@const mark = run.text.trim() ? run.marks?.[index] : undefined}{#if mark === 'em'}<em>{@render marked(run, index + 1)}</em>{:else if mark === 'strong'}<strong>{@render marked(run, index + 1)}</strong>{:else if mark === 'code'}<code>{@render marked(run, index + 1)}</code>{:else if mark === 'sup'}<sup>{@render marked(run, index + 1)}</sup>{:else if mark === 'sub'}<sub>{@render marked(run, index + 1)}</sub>{:else}{run.text}{/if}{/snippet}
