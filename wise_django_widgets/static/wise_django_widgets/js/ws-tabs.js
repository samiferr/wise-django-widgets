(() => {
    function wsTabs() {
        // DOM handles and requests stay outside Alpine's reactive data.
        const requests = new Map();
        const loaded = new Set();
        let root;
        let slowTimer;
        let observer;

        const tab = id => root.querySelector(`:scope > .ws-tabs__list > [data-tab="${CSS.escape(id)}"]`);
        const panel = id => root.querySelector(`:scope > .ws-tabs__body > [data-panel="${CSS.escape(id)}"]`);

        return {
            active: '',
            slow: false,
            failed: false,

            init() {
                root = this.$el;
                this.active = root.dataset.active;
                observer = new ResizeObserver(() => this.moveIndicator(false));
                observer.observe(this.$refs.list);
                for (const link of this.$refs.list.querySelectorAll(':scope > [data-tab]')) observer.observe(link);
                this.$nextTick(() => {
                    this.moveIndicator(false);
                    root.classList.add('ws-tabs--ready');
                    this.load(this.active);
                });
            },

            destroy() {
                observer?.disconnect();
                clearTimeout(slowTimer);
                for (const request of requests.values()) request.abort();
            },

            moveIndicator(animate) {
                const link = tab(this.active);
                const { indicator } = this.$refs;
                indicator.style.transition = animate ? '' : 'none';
                indicator.style.width = `${link.offsetWidth}px`;
                indicator.style.height = `${link.offsetHeight}px`;
                indicator.style.transform = `translate(${link.offsetLeft}px, ${link.offsetTop}px)`;
            },

            onClick(event) {
                // Leave modified clicks to the browser, so a tab can open in a new window.
                if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                event.preventDefault();
                this.select(event.currentTarget.dataset.tab);
            },

            onKeydown(event) {
                const links = [...this.$refs.list.querySelectorAll(':scope > [data-tab]')];
                const index = links.indexOf(event.target);
                if (index < 0) return;
                const forward = getComputedStyle(root).direction === 'rtl' ? 'ArrowLeft' : 'ArrowRight';
                let next;
                if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
                    next = index + (event.key === forward ? 1 : -1);
                } else if (event.key === 'Home') next = 0;
                else if (event.key === 'End') next = links.length - 1;
                else if (event.key === ' ') next = index;
                else return;
                event.preventDefault();
                const link = links[(next + links.length) % links.length];
                link.focus();
                this.select(link.dataset.tab);
            },

            select(id) {
                if (id === this.active) {
                    if (this.failed) this.load(id);
                    return;
                }
                // A request for the tab being left is no longer wanted.
                requests.get(this.active)?.abort();
                requests.delete(this.active);
                this.active = id;
                this.moveIndicator(true);
                tab(id).scrollIntoView({ block: 'nearest', inline: 'nearest' });
                this.load(id);
            },

            async load(id) {
                clearTimeout(slowTimer);
                this.slow = false;
                this.failed = false;
                if (loaded.has(id) && root.dataset.cache === 'true') return;

                requests.get(id)?.abort();
                const controller = new AbortController();
                requests.set(id, controller);
                loaded.delete(id);
                const target = panel(id);
                target.replaceChildren();
                target.setAttribute('aria-busy', 'true');
                slowTimer = setTimeout(() => { this.slow = true; }, Number(root.dataset.loadingDelay));

                try {
                    const response = await fetch(tab(id).href, {
                        signal: controller.signal,
                        headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
                    });
                    if (!response.ok) throw new Error('Could not load the tab');
                    const html = await response.text();
                    // A whole document (such as a login page after a redirect) is not a fragment.
                    if (/^\s*(<!--[\s\S]*?-->\s*)*<(!doctype|html)\b/i.test(html)) {
                        throw new Error('Expected an HTML fragment');
                    }
                    if (controller.signal.aborted) return;
                    const template = document.createElement('template');
                    template.innerHTML = html;
                    const content = document.createElement('div');
                    content.className = 'ws-tabs__content';
                    content.append(template.content);
                    // Alpine sets up any x-data in the fragment when it is inserted.
                    target.replaceChildren(content);
                    loaded.add(id);
                    target.dispatchEvent(new CustomEvent('ws-tabs:loaded', { bubbles: true, detail: { id } }));
                } catch {
                    if (controller.signal.aborted) return;
                    this.failed = true;
                } finally {
                    if (!controller.signal.aborted) {
                        requests.delete(id);
                        target.removeAttribute('aria-busy');
                        clearTimeout(slowTimer);
                        this.slow = false;
                    }
                }
            },
        };
    }

    window.wsTabs = wsTabs;
})();
