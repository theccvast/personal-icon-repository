// By 小迪同学，mail:d_songbo@126.com
// Github：https://github.com/xushier

        let currentImageType = 'all';
        let currentLibraryId = '';
        let currentLibraryNames = new Map();
        let currentSearchQuery = '';
        let selectedFiles = [];
        let sectionObserver;
        let dockAnimationFrame;
        let hiddenIconUndo;
        let hiddenIconToastTimer;
        const navigationLetters = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ', '#'];

        function libraryIconApiPath(libraryId, relativePath) {
            const path = relativePath.split('/').map(encodeURIComponent).join('/');
            return '/api/libraries/' + encodeURIComponent(libraryId) + '/hidden-icons/' + path;
        }

        function hideIconActionToast() {
            clearTimeout(hiddenIconToastTimer);
            hiddenIconToastTimer = undefined;
            hiddenIconUndo = undefined;
            document.getElementById('icon-action-toast').hidden = true;
        }

        function showHiddenIconUndo(image) {
            clearTimeout(hiddenIconToastTimer);
            hiddenIconUndo = {
                libraryId: image.library_id,
                relativePath: image.relative_path,
            };
            document.getElementById('icon-action-toast-message').textContent = image.name + ' 已隐藏';
            document.getElementById('icon-action-toast').hidden = false;
            hiddenIconToastTimer = setTimeout(hideIconActionToast, 6000);
        }

        async function refreshAfterHiddenIconChange() {
            await loadLibraries();
            await loadImages();
            if (typeof refreshUpstreamLibraryStatus === 'function') {
                await refreshUpstreamLibraryStatus().catch(() => {});
            }
        }

        async function hideLibraryIcon(image) {
            const response = await fetch(libraryIconApiPath(image.library_id, image.relative_path), {
                method: 'PUT',
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.message || '隐藏图标失败');
            showHiddenIconUndo(image);
            await refreshAfterHiddenIconChange();
        }

        async function undoHiddenIcon() {
            if (!hiddenIconUndo) return;
            const pending = hiddenIconUndo;
            const response = await fetch(libraryIconApiPath(pending.libraryId, pending.relativePath), {
                method: 'DELETE',
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.message || '恢复图标失败');
            hideIconActionToast();
            await refreshAfterHiddenIconChange();
        }

        function setImageLibrary(libraryId) {
            currentLibraryId = libraryId;
            currentSearchQuery = "";
            document.getElementById("search").value = "";
            updateLibraryButtonState();
            loadImages();
        }

        function updateLibraryButtonState() {
            document.querySelectorAll("#category-tabs .category-button").forEach(button => {
                const isActive = button.dataset.libraryId === currentLibraryId;
                button.classList.toggle("is-active", isActive);
                button.setAttribute("aria-pressed", String(isActive));
            });
        }

        async function loadLibraries() {
            const response = await fetch("/api/libraries");
            const data = await response.json();
            if (!response.ok) throw new Error(data.message || "读取图标库列表失败");
            const tabs = document.getElementById("category-tabs");
            tabs.replaceChildren();
            currentLibraryNames = new Map();
            const addLibraryButton = (libraryId, label, iconClass) => {
                const button = document.createElement("button");
                button.type = "button";
                button.className = "category-button";
                button.dataset.libraryId = libraryId;
                button.setAttribute("aria-pressed", "false");
                button.innerHTML = "<i class=\"" + iconClass + "\" aria-hidden=\"true\"></i><span></span>";
                button.querySelector("span").textContent = label;
                button.addEventListener("click", () => setImageLibrary(libraryId));
                tabs.appendChild(button);
            };
            addLibraryButton("", "所有", "fas fa-grip-lines");
            data.libraries.forEach(library => {
                currentLibraryNames.set(library.id, library.name);
                addLibraryButton(library.id, library.name, "fas fa-layer-group");
            });
            if (data.libraries.length) {
                currentLibraryNames.set("upload", "自定义图标");
                addLibraryButton("upload", "自定义", "fas fa-upload");
            }
            if (!Array.from(tabs.querySelectorAll(".category-button")).some(button => button.dataset.libraryId === currentLibraryId)) {
                currentLibraryId = "";
            }
            tabs.classList.toggle("hidden", data.libraries.length === 0);
            updateLibraryButtonState();
            return data.libraries;
        }

        function formatImageDimensions(image) {
            if (!Number.isFinite(image.width) || !Number.isFinite(image.height)) {
                return '尺寸未知';
            }
            return String(image.width) + ' x ' + String(image.height);
        }

        async function loadImages() {
            const search = document.getElementById('search').value;
            currentSearchQuery = search;
            const parameters = new URLSearchParams({type: "all", search});
            if (currentLibraryId) parameters.set("library", currentLibraryId);

            try {
                const response = await fetch(`/images?${parameters}`);
                if (!response.ok) throw new Error('加载图标失败');
                const images = await response.json();
                renderImages(images);
                updateStatus(images.length);
            } catch (error) {
                document.getElementById('image-container').replaceChildren();
                renderLetterNavigation(new Map());
                document.getElementById('status').textContent = error.message || '加载图标失败';
            }
        }

        function renderImages(images) {
            const container = document.getElementById('image-container');
            const groupedImages = new Map();
            navigationLetters.forEach(letter => groupedImages.set(letter, []));
            images.forEach(image => {
                const initial = navigationLetters.includes(image.initial) ? image.initial : '#';
                groupedImages.get(initial).push(image);
            });

            if (sectionObserver) sectionObserver.disconnect();
            container.replaceChildren();

            if (images.length === 0) {
                const emptyState = document.createElement('p');
                emptyState.className = 'empty-state';
                emptyState.textContent = currentSearchQuery ? '未找到匹配的图标' : '暂无图标';
                container.appendChild(emptyState);
            } else {
                navigationLetters.forEach(letter => {
                    const group = groupedImages.get(letter);
                    if (!group.length) return;

                    const section = document.createElement('section');
                    section.className = 'icon-group';
                    section.id = `icon-section-${letter === '#' ? 'number' : letter}`;
                    section.dataset.initial = letter;

                    const heading = document.createElement('h2');
                    heading.className = 'icon-group-heading';
                    heading.textContent = letter;
                    section.appendChild(heading);

                    const grid = document.createElement('div');
                    grid.className = 'icon-group-grid';
                    group.forEach(image => grid.appendChild(createImageCard(image)));
                    section.appendChild(grid);
                    container.appendChild(section);
                });
            }

            renderLetterNavigation(groupedImages);
            observeIconGroups();
            initLazyLoad();
        }

        function createImageCard(image) {
            const imgElement = document.createElement('img');
            const isSvg = image.name.toLowerCase().endsWith('.svg');
            const originalUrl = window.location.origin + image.original_path;
            const copyUrl = buildIconCopyUrl(image);
            imgElement.src = isSvg ? originalUrl : window.location.origin + image.thumbnail_path;
            imgElement.dataset.original = originalUrl;
            imgElement.classList.add('w-16', 'h-16', 'object-cover', 'cursor-pointer', 'lazy');

            const filenameDiv = document.createElement('div');
            filenameDiv.textContent = image.name;
            filenameDiv.classList.add('filename', 'text-center', 'mt-2', 'px-2', 'py-1');

            const libraryDiv = document.createElement('div');
            libraryDiv.textContent = image.library_name || '未知图标库';
            libraryDiv.classList.add('library-name', 'text-center', 'text-xs', 'text-gray-500', 'mb-1');

            const dimensionsDiv = document.createElement('div');
            dimensionsDiv.textContent = formatImageDimensions(image);
            dimensionsDiv.classList.add('text-xs', 'text-gray-500', 'mb-1');

            const imageWrapper = document.createElement('div');
            imageWrapper.classList.add('image-card', 'flex', 'flex-col', 'items-center', 'p-2', 'relative', 'fade-in');
            imageWrapper.append(imgElement, filenameDiv, libraryDiv, dimensionsDiv);

            const imageButtons = document.createElement('div');
            imageButtons.classList.add('image-buttons', 'flex', 'justify-center', 'w-full', 'mt-2');
            const zoomButton = document.createElement('button');
            zoomButton.innerHTML = '<i class="fas fa-search-plus"></i>';
            zoomButton.classList.add('icon-action');
            zoomButton.title = '预览图标';
            zoomButton.setAttribute('aria-label', '预览图标');
            zoomButton.onclick = event => {
                event.stopPropagation();
                showPreviewPopup(originalUrl);
            };

            if (image.type === 'upload') {
                const deleteButton = document.createElement('button');
                deleteButton.innerHTML = '<i class="fas fa-trash"></i>';
                deleteButton.classList.add('icon-action', 'delete-action');
                deleteButton.title = '删除图标';
                deleteButton.setAttribute('aria-label', '删除图标');
                deleteButton.onclick = event => {
                    event.stopPropagation();
                    showDeleteConfirmation(image.name, imageWrapper);
                };
                imageButtons.appendChild(deleteButton);
            } else if (image.library_id && image.relative_path) {
                const hideButton = document.createElement('button');
                hideButton.innerHTML = '<i class="fas fa-eye-slash"></i>';
                hideButton.classList.add('icon-action');
                hideButton.title = '隐藏图标';
                hideButton.setAttribute('aria-label', '隐藏图标');
                hideButton.onclick = async event => {
                    event.stopPropagation();
                    hideButton.disabled = true;
                    try {
                        await hideLibraryIcon(image);
                    } catch (error) {
                        hideButton.disabled = false;
                        alert(error.message || '隐藏图标失败');
                    }
                };
                imageButtons.appendChild(hideButton);
            }

            imageButtons.appendChild(zoomButton);
            imageWrapper.appendChild(imageButtons);

            const copySuccess = document.createElement('div');
            copySuccess.classList.add('copy-success');
            copySuccess.textContent = '复制成功';
            imageWrapper.appendChild(copySuccess);

            new ClipboardJS(imageWrapper, {text: () => copyUrl}).on('success', () => {
                copySuccess.classList.add('active');
                setTimeout(() => copySuccess.classList.remove('active'), 2000);
            });

            return imageWrapper;
        }

        function updateStickyOffsets() {
            const header = document.querySelector('.site-header');
            const navigation = document.getElementById('letter-nav');
            if (!header || !navigation) return;
            document.documentElement.style.setProperty('--header-height', header.offsetHeight + 'px');
            document.documentElement.style.setProperty('--letter-nav-height', navigation.offsetHeight + 'px');
        }

        function renderLetterNavigation(groupedImages) {
            const list = document.getElementById('letter-nav-list');
            list.replaceChildren();
            navigationLetters.forEach(letter => {
                const hasImages = groupedImages.get(letter)?.length > 0;
                const button = document.createElement('button');
                button.className = 'letter-nav-button';
                button.textContent = letter;
                button.dataset.letter = letter;
                button.disabled = !hasImages;
                button.title = hasImages ? `跳转到 ${letter}` : `没有 ${letter} 开头的图标`;
                button.setAttribute('aria-label', button.title);
                button.addEventListener('click', () => scrollToLetter(letter));
                list.appendChild(button);
            });
            initLetterDock();
            requestAnimationFrame(updateStickyOffsets);
        }

        function scrollToLetter(letter) {
            const section = document.getElementById(`icon-section-${letter === '#' ? 'number' : letter}`);
            if (!section) return;
            setActiveLetter(letter);
            section.scrollIntoView({behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'});
        }

        function setActiveLetter(letter) {
            document.querySelectorAll('.letter-nav-button').forEach(button => {
                button.classList.toggle('is-active', button.dataset.letter === letter);
                button.setAttribute('aria-current', button.dataset.letter === letter ? 'true' : 'false');
            });
        }

        function observeIconGroups() {
            const sections = document.querySelectorAll('.icon-group');
            if (!sections.length) return;
            sectionObserver = new IntersectionObserver(entries => {
                const visible = entries.filter(entry => entry.isIntersecting);
                if (!visible.length) return;
                visible.sort((left, right) => Math.abs(left.boundingClientRect.top) - Math.abs(right.boundingClientRect.top));
                setActiveLetter(visible[0].target.dataset.initial);
            }, {rootMargin: '-12% 0px -70% 0px', threshold: 0});
            sections.forEach(section => sectionObserver.observe(section));
            setActiveLetter(sections[0].dataset.initial);
        }

        function initLetterDock() {
            const navigation = document.getElementById('letter-nav');
            if (!window.matchMedia('(hover: hover) and (prefers-reduced-motion: no-preference)').matches) return;
            navigation.onpointermove = event => {
                cancelAnimationFrame(dockAnimationFrame);
                dockAnimationFrame = requestAnimationFrame(() => {
                    navigation.querySelectorAll('.letter-nav-button:not(:disabled)').forEach(button => {
                        const rect = button.getBoundingClientRect();
                        const distance = Math.abs(event.clientY - (rect.top + rect.height / 2));
                        const scale = 1 + Math.max(0, 1 - distance / 78) * 0.65;
                        button.style.setProperty('--dock-scale', scale.toFixed(3));
                    });
                });
            };
            navigation.onpointerleave = () => {
                navigation.querySelectorAll('.letter-nav-button').forEach(button => button.style.removeProperty('--dock-scale'));
            };
        }

        // 初始化懒加载
        function initLazyLoad() {
            const lazyImages = document.querySelectorAll('img.lazy');
            const observer = new IntersectionObserver((entries, observer) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        const img = entry.target;
                        img.src = img.dataset.original; // 加载原图
                        img.classList.remove('lazy');
                        observer.unobserve(img);
                    }
                });
            });

            lazyImages.forEach(img => {
                observer.observe(img);
            });
        }

        // 更新状态显示
        function updateStatus(count) {
            const statusElement = document.getElementById('status');
            statusElement.textContent = currentSearchQuery
                ? `已匹配 ${count} 个图标`
                : `当前：${currentLibraryNames.get(currentLibraryId) || "所有图标"} · ${count} 个`;
        }

        // 处理回车键
        function handleKeyPress(event) {
            if (event.key === 'Enter') {
                loadImages();
            }
        }

        // 切换日间/夜间模式
        function toggleMode() {
            const body = document.body;
            const toggleButton = document.getElementById('toggle-mode');
            if (body.classList.contains('day-mode')) {
                body.classList.remove('day-mode');
                body.classList.add('night-mode');
                toggleButton.innerHTML = '<i class="fas fa-sun"></i><span class="hidden md:inline">日间模式</span>';
            } else {
                body.classList.remove('night-mode');
                body.classList.add('day-mode');
                toggleButton.innerHTML = '<i class="fas fa-moon"></i><span class="hidden md:inline">夜间模式</span>';
            }
        }

        // 检测系统主题偏好并自动切换模式
        function autoToggleMode() {
            const isDarkMode = window.matchMedia('(prefers-color-scheme: dark)').matches;
            const body = document.body;
            const toggleButton = document.getElementById('toggle-mode');

            if (isDarkMode) {
                body.classList.remove('day-mode');
                body.classList.add('night-mode');
                toggleButton.innerHTML = '<i class="fas fa-sun"></i><span class="hidden md:inline">日间模式</span>';
            } else {
                body.classList.remove('night-mode');
                body.classList.add('day-mode');
                toggleButton.innerHTML = '<i class="fas fa-moon"></i><span class="hidden md:inline">夜间模式</span>';
            }
        }


        function showUploadPopup() {
            const popup = document.getElementById('upload-popup');
            const overlay = document.createElement('div');
            overlay.classList.add('overlay', 'active');
            overlay.style.zIndex = '1001'; // 设置 overlay 的 z-index
            popup.style.zIndex = '1002'; // 设置上传弹窗的 z-index
            document.body.appendChild(overlay);
            popup.classList.add('active');
        
            // 点击周围区域关闭弹窗
            overlay.addEventListener('click', () => {
                closeUploadPopup();
            });
        }

        // 关闭上传弹窗
        function closeUploadPopup() {
            const popup = document.getElementById('upload-popup');
            const overlay = document.querySelector('.overlay.active');
            if (overlay) {
                document.body.removeChild(overlay);
            }
            popup.classList.remove('active');
        }

        // 允许的文件格式
        const allowedFormats = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp', 'tiff', 'apng', 'ico', 'tif'];
        
        // 处理文件选择
        function handleFileSelect() {
            const files = document.getElementById('file-input').files;
            if (files.length > 0) {
                selectedFiles = Array.from(files).filter(file => {
                    const extension = file.name.split('.').pop().toLowerCase();
                    return allowedFormats.includes(extension);
                });
        
                if (selectedFiles.length < files.length) {
                    alert('文件格式不支持！仅支持：png, jpg, jpeg, gif, webp, svg, bmp, tiff, apng, ico, tif');
                }
        
                updateFileList();
            }
        }

        // 更新文件列表
        function updateFileList() {
            const fileList = document.getElementById('file-list');
            selectedFiles.forEach((file, index) => {
                const fileItem = document.createElement('div');
                fileItem.textContent = `${index + 1}. ${file.name}`;
                fileItem.classList.add('text-sm', 'text-gray-700');
                fileList.appendChild(fileItem);
            });
        }

        // 上传文件
        function uploadFiles() {
            if (selectedFiles.length === 0) {
                alert('请先选择文件！');
                return;
            }
        
            const formData = new FormData();
            selectedFiles.forEach(file => {
                formData.append('file', file); // 添加所有文件
            });
        
            const xhr = new XMLHttpRequest();
            xhr.open('POST', '/upload-image', true);
        
            xhr.upload.onprogress = function(event) {
                if (event.lengthComputable) {
                    const percentComplete = (event.loaded / event.total) * 100;
                    document.getElementById('progress-bar').style.width = percentComplete + '%';
                    document.getElementById('upload-status').textContent = '上传中...';
                }
            };
        
            xhr.onload = function() {
                if (xhr.status === 200) {
                    document.getElementById('upload-status').textContent = '上传完成';
                    selectedFiles = []; // 清空已选择文件
                    updateFileList(); // 更新文件列表
                    loadImages(); // 刷新图片显示
                } else {
                    document.getElementById('upload-status').textContent = '上传失败';
                }
            };
        
            xhr.send(formData);
        }

        // 显示预览弹窗
        function showPreviewPopup(imageUrl) {
            const popup = document.createElement('div');
            popup.classList.add('popup');
            const popupImg = document.createElement('img');
            popupImg.src = imageUrl;
            popupImg.style.maxWidth = '90%';
            popupImg.style.maxHeight = '90%';
            popupImg.style.margin = '0 auto'; // 居中
            popupImg.style.objectFit = 'contain'; // 保持图片比例
            popupImg.style.opacity = '0'; // 初始透明度为 0
            popupImg.style.transform = 'scale(0.8)'; // 初始缩放为 0.8
            popup.appendChild(popupImg);
        
            const overlay = document.createElement('div');
            overlay.classList.add('overlay');
        
            document.body.appendChild(overlay);
            document.body.appendChild(popup);
        
            // 添加动画
            setTimeout(() => {
                popup.classList.add('active');
                overlay.classList.add('active');
                popupImg.style.opacity = '1'; // 透明度变为 1
                popupImg.style.transform = 'scale(1)'; // 缩放变为 1
                popupImg.style.transition = 'opacity 0.3s ease, transform 0.3s ease'; // 添加过渡效果
            }, 10);
        
            // 点击任意位置关闭弹窗
            overlay.addEventListener('click', () => {
                popup.classList.remove('active');
                overlay.classList.remove('active');
                setTimeout(() => {
                    document.body.removeChild(overlay);
                    document.body.removeChild(popup);
                }, 300);
            });
        }

        // 显示删除确认弹窗
        function showDeleteConfirmation(imageName, imageWrapper) {
            const confirmationPopup = document.createElement('div');
            confirmationPopup.classList.add('copy-success', 'active');
            confirmationPopup.style.width = imageWrapper.offsetWidth + 'px';
            confirmationPopup.style.height = imageWrapper.offsetHeight + 'px';
            confirmationPopup.style.display = 'flex';
            confirmationPopup.style.flexDirection = 'column';
            confirmationPopup.style.justifyContent = 'center';
            confirmationPopup.style.alignItems = 'center';
            confirmationPopup.style.fontSize = '1rem'; // 增大文字大小
            confirmationPopup.style.borderRadius = '0'; // 取消圆角
            confirmationPopup.innerHTML = `
                <p style="margin-bottom: 0.5rem;">确认删除？</p> <!-- 减少下边距 -->
                <div style="display: flex; gap: 0.5rem; flex-direction: column; align-items: center;">
                    <button onclick="event.stopPropagation(); deleteImage('${imageName}', this.parentElement.parentElement)" class="p-1 bg-green-500 text-white rounded-lg hover:bg-green-600 focus:outline-none focus:ring-2 focus:ring-green-500">确认</button>
                    <button onclick="event.stopPropagation(); closeDeletePopup(this.parentElement.parentElement)" class="p-1 bg-red-500 text-white rounded-lg hover:bg-red-600 focus:outline-none focus:ring-2 focus:ring-red-500">取消</button>
                </div>
            `;
            imageWrapper.appendChild(confirmationPopup);
        }

        // 删除图片
        function deleteImage(imageName, popup) {
            fetch('/delete-image', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ image_name: imageName }),
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    popup.remove();
                    loadImages();
                }
            });
        }

        // 关闭删除确认弹窗
        function closeDeletePopup(popup) {
            popup.remove();
        }

        // 初始化页面
        document.addEventListener('DOMContentLoaded', function () {
            // 自动切换模式
            autoToggleMode();

            // 监听系统主题变化
            window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
                autoToggleMode();
            });

            // 根据实际 HD-Icons 图标库状态决定是否显示分类控件。
            Promise.all([
                loadLibraries(),
                loadCopyUrlSettings().catch(error => console.warn(error.message)),
            ]).finally(loadImages);
            window.addEventListener('resize', updateStickyOffsets);

            // 绑定模式切换按钮
            document.getElementById('toggle-mode').addEventListener('click', toggleMode);
            document.getElementById('undo-hidden-icon').addEventListener('click', async event => {
                event.stopPropagation();
                const button = event.currentTarget;
                button.disabled = true;
                try {
                    await undoHiddenIcon();
                } catch (error) {
                    alert(error.message || '恢复图标失败');
                } finally {
                    button.disabled = false;
                }
            });

            // 读取同步设置并绑定同步控制
            loadUpstreamSyncSetting().catch(() => alert("读取同步设置失败"));
            document.getElementById("upstream-sync-toggle").addEventListener("change", async event => {
                const enabled = event.target.checked;
                upstreamSyncEnabled = enabled;
                if (enabled) {
                    lockUpstreamLibraryControls();
                } else {
                    renderUpstreamSyncState();
                }
                try {
                    await updateUpstreamSyncSetting(enabled);
                    await refreshUpstreamLibraryStatus();
                } catch (error) {
                    upstreamSyncInProgress = false;
                    await loadUpstreamSyncSetting().catch(() => {});
                    await refreshUpstreamLibraryStatus().catch(() => {});
                    alert(error.message || "保存同步设置失败");
                }
            });
            // 绑定上传弹窗事件
            document.getElementById('drop-zone').addEventListener('click', function() {
                document.getElementById('file-input').click();
            });

            document.getElementById('drop-zone').addEventListener('dragover', function(event) {
                event.preventDefault();
                event.stopPropagation();
                event.dataTransfer.dropEffect = 'copy';
            });

            document.getElementById('drop-zone').addEventListener('drop', function(event) {
                event.preventDefault();
                event.stopPropagation();
                const files = event.dataTransfer.files;
                if (files.length > 0) {
                    selectedFiles = Array.from(files); // 更新文件列表
                    updateFileList();
                }
            });
        });
