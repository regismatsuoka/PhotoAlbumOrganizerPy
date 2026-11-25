import asyncio
import io
import os
import threading
from collections.abc import Callable, Coroutine
from datetime import date
from pathlib import Path
from typing import Any

from photo_album_organizer.application.album_service import AlbumService
from photo_album_organizer.application.editor_service import EditorService
from photo_album_organizer.application.settings_service import (
    AppSettings,
    SettingsError,
    SettingsService,
)
from photo_album_organizer.application.user_profile_service import UserProfileService
from photo_album_organizer.domain.metadata import PhotoMetadata
from photo_album_organizer.domain.rename_plan import MetadataDraft
from photo_album_organizer.domain.search import PhotoSearchCriteria
from photo_album_organizer.media.thumbnails import ThumbnailService
from photo_album_organizer.platform.windows import create_storage

PAGE_TILE_COUNT = 10


def main() -> None:
    try:
        from kivy.app import App
        from kivy.clock import Clock
        from kivy.core.image import Image as CoreImage
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.button import Button
        from kivy.uix.checkbox import CheckBox
        from kivy.uix.filechooser import FileChooserListView
        from kivy.uix.gridlayout import GridLayout
        from kivy.uix.image import Image
        from kivy.uix.label import Label
        from kivy.uix.popup import Popup
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.spinner import Spinner
        from kivy.uix.textinput import TextInput
    except ImportError as error:
        raise SystemExit(
            "Kivy is required for the UI. Install with: pip install -e '.[ui]'"
        ) from error

    class PhotoOrganizerRoot(BoxLayout):
        def __init__(self, **kwargs: Any) -> None:
            super().__init__(orientation="vertical", padding=8, spacing=8, **kwargs)
            from kivy.utils import platform

            if platform == "android":
                from photo_album_organizer.platform.android import settings_path

                self.settings = SettingsService(settings_path())
            else:
                self.settings = SettingsService()
            self.album: AlbumService | None = None
            self.editor: EditorService | None = None
            self.thumbnails: ThumbnailService | None = None
            self.photos: tuple[PhotoMetadata, ...] = ()
            self.filtered_photos: tuple[PhotoMetadata, ...] = ()
            self.criteria = PhotoSearchCriteria(only_without_information=True)
            self.selected: PhotoMetadata | None = None
            self.marked: set[str] = set()
            self.page_index = 0
            self.carousel_index = 0
            self.current_folder = ""
            self._last_document_snapshot: tuple[tuple[str, str], ...] = ()
            self._polling = False
            self._mutation_active = False
            self._async_loop = asyncio.new_event_loop()
            self._async_thread = threading.Thread(
                target=self._async_loop.run_forever,
                daemon=True,
                name="photo-album-async",
            )
            self._async_thread.start()
            self._build_header()
            self._build_filters()
            self._build_gallery()
            self._build_editor()
            self._build_status()
            Clock.schedule_once(lambda _dt: self._restore_last_folder())
            self._poll_event = Clock.schedule_interval(
                lambda _dt: self._poll_external_changes(),
                2.0,
            )

        def _build_header(self) -> None:
            row = BoxLayout(size_hint_y=None, height=112, spacing=4)
            profile_box = BoxLayout(orientation="vertical", size_hint_x=None, width=150)
            self.profile_avatar = Image(
                allow_stretch=True,
                keep_ratio=True,
                opacity=0,
            )
            profiles = UserProfileService().load()
            self.user = Spinner(
                text=profiles[0].display_name,
                values=tuple(profile.display_name for profile in profiles),
                size_hint_y=None,
                height=32,
            )
            self._profile_logins = {
                profile.display_name: profile.login_name for profile in profiles
            }
            self._profile_avatars = {
                profile.display_name: profile.avatar_asset for profile in profiles
            }
            self.user.bind(text=lambda _spinner, value: self._profile_changed(value))
            profile_box.add_widget(self.profile_avatar)
            profile_box.add_widget(self.user)
            row.add_widget(profile_box)
            row.add_widget(
                Button(text="Selecionar pasta", on_release=lambda _button: self._choose_folder())
            )
            row.add_widget(Button(text="Atualizar", on_release=lambda _button: self.refresh()))
            row.add_widget(
                Button(text="Excluir marcadas", on_release=lambda _button: self._confirm_delete())
            )
            self.add_widget(row)

        def _build_filters(self) -> None:
            row = BoxLayout(size_hint_y=None, height=96, spacing=4)
            self.free_text = TextInput(hint_text="Texto livre", multiline=False)
            self.location = TextInput(hint_text="Local", multiline=False)
            self.person = TextInput(hint_text="Pessoa", multiline=False)
            self.keyword = TextInput(hint_text="Palavra-chave", multiline=False)
            self.date_from = TextInput(hint_text="Data inicial YYYY-MM-DD", multiline=False)
            self.date_to = TextInput(hint_text="Data final YYYY-MM-DD", multiline=False)
            self.completeness = Spinner(
                text="Sem informação",
                values=("Todos", "Sem informação", "Incompletos", "100% completos", "Não padrão"),
            )
            self.completeness.bind(
                text=lambda _spinner, _value: self._apply_filter()
            )
            for widget in (
                self.free_text,
                self.location,
                self.person,
                self.keyword,
                self.date_from,
                self.date_to,
                self.completeness,
            ):
                row.add_widget(widget)
            row.add_widget(Button(text="Filtrar", on_release=lambda _button: self._apply_filter()))
            self.add_widget(row)

        def _build_gallery(self) -> None:
            controls = BoxLayout(size_hint_y=None, height=40, spacing=4)
            self.previous_button = Button(
                text="100 anteriores",
                disabled=True,
                on_release=lambda _button: self._change_page(-1),
            )
            self.next_button = Button(
                text="Próximos 100",
                disabled=True,
                on_release=lambda _button: self._change_page(1),
            )
            controls.add_widget(self.previous_button)
            controls.add_widget(self.next_button)
            self.previous_carousel_button = Button(
                text="10 anteriores",
                disabled=True,
                on_release=lambda _button: self._change_carousel(-1),
            )
            self.next_carousel_button = Button(
                text="Próximas 10",
                disabled=True,
                on_release=lambda _button: self._change_carousel(1),
            )
            controls.add_widget(self.previous_carousel_button)
            controls.add_widget(self.next_carousel_button)
            self.add_widget(controls)
            scroll = ScrollView(
                do_scroll_x=True,
                do_scroll_y=False,
                bar_width=8,
            )
            self.gallery = GridLayout(
                rows=1,
                spacing=12,
                padding=(12, 12),
                size_hint=(None, None),
                height=344,
                col_default_width=300,
                col_force_default=True,
                row_default_height=320,
                row_force_default=True,
            )
            self.gallery.bind(minimum_width=self.gallery.setter("width"))
            scroll.add_widget(self.gallery)
            self.add_widget(scroll)

        def _build_editor(self) -> None:
            row = BoxLayout(size_hint_y=None, height=170, spacing=4)
            fields = GridLayout(cols=2, spacing=3)
            self.date_token = TextInput(hint_text="AAAAMMDD", multiline=False)
            self.edit_location = TextInput(hint_text="Local", multiline=False)
            self.edit_people = TextInput(hint_text="Pessoas (vírgula)", multiline=False)
            self.edit_keywords = TextInput(hint_text="Palavras-chave (vírgula)", multiline=False)
            for label, widget in (
                ("Data", self.date_token),
                ("Local", self.edit_location),
                ("Pessoas", self.edit_people),
                ("Tags", self.edit_keywords),
            ):
                fields.add_widget(Label(text=label, size_hint_x=0.25))
                fields.add_widget(widget)
            actions = BoxLayout(orientation="vertical", spacing=4, size_hint_x=0.35)
            actions.add_widget(
                Button(text="Visualizar foto", on_release=lambda _button: self._lightbox())
            )
            actions.add_widget(Button(text="Salvar", on_release=lambda _button: self._save()))
            actions.add_widget(
                Button(text="Salvar lote", on_release=lambda _button: self._save(batch=True))
            )
            actions.add_widget(
                Button(
                    text="Excluir selecionada",
                    on_release=lambda _button: self._confirm_delete(selected_only=True),
                )
            )
            row.add_widget(fields)
            row.add_widget(actions)
            self.add_widget(row)

        def _build_status(self) -> None:
            self.status = Label(
                text="Pronto. Selecione uma pasta.",
                size_hint_y=None,
                height=30,
            )
            self.add_widget(self.status)

        def _choose_folder(self) -> None:
            from kivy.utils import platform

            if platform == "android":
                from android import mActivity

                from photo_album_organizer.platform.android import request_tree_uri

                request_tree_uri(mActivity, self._select_android_folder)
                return
            chooser = FileChooserListView(path=str(Path.home()))
            popup = Popup(title="Selecionar pasta do álbum", content=chooser, size_hint=(0.9, 0.9))
            chooser.bind(
                selection=lambda _chooser, selection: (
                    self._select_folder(selection[0]) if selection else None
                )
            )
            chooser.bind(on_submit=lambda chooser, selection, _touch: popup.dismiss())
            self._folder_popup = popup
            popup.open()

        def _select_folder(self, folder: str) -> None:
            if not Path(folder).is_dir():
                return
            self.current_folder = folder
            if hasattr(self, "_folder_popup"):
                self._folder_popup.dismiss()
            self._open_folder(folder)

        def _select_android_folder(self, tree_uri: str) -> None:
            Clock.schedule_once(lambda _dt: self._open_android_folder(tree_uri))

        def _restore_last_folder(self) -> None:
            configured_folder = os.environ.get("PHOTO_ALBUM_FOLDER")
            if configured_folder:
                if Path(configured_folder).is_dir():
                    self._open_folder(configured_folder)
                else:
                    self.status.text = f"Pasta configurada indisponível: {configured_folder}"
                return
            try:
                settings = self.settings.load()
            except (OSError, ValueError, SettingsError) as error:
                self.status.text = f"Não foi possível restaurar a pasta: {error}"
                return
            initial = settings.last_album_reference
            if settings.last_album_platform == "android" and initial:
                self._open_android_folder(initial)
            elif initial and Path(initial).is_dir():
                self._open_folder(initial)

        def _open_folder(self, folder: str) -> None:
            self.current_folder = folder
            storage = create_storage(folder)
            self.album = AlbumService(storage)
            self.editor = EditorService(storage)
            if self.thumbnails is not None:
                self.thumbnails.close()
            self.thumbnails = ThumbnailService(storage)
            try:
                self.settings.save(
                    AppSettings(
                        last_album_reference=folder,
                        last_album_platform="windows",
                    )
                )
            except OSError as error:
                self.status.text = f"Não foi possível salvar a pasta: {error}"
            self.refresh()

        def _open_android_folder(self, tree_uri: str) -> None:
            from android import mActivity

            from photo_album_organizer.platform.android import PyjniusAndroidDocumentsBridge
            from photo_album_organizer.storage.android_documents import AndroidDocumentsStorage

            storage = AndroidDocumentsStorage(
                tree_uri,
                PyjniusAndroidDocumentsBridge(mActivity),
            )
            self.current_folder = tree_uri
            self.album = AlbumService(storage)
            self.editor = EditorService(storage)
            if self.thumbnails is not None:
                self.thumbnails.close()
            self.thumbnails = ThumbnailService(storage)
            try:
                self.settings.save(
                    AppSettings(
                        last_album_reference=tree_uri,
                        last_album_platform="android",
                    )
                )
            except OSError as error:
                self.status.text = f"Não foi possível salvar o acesso SAF: {error}"
            self.refresh()

        def refresh(self) -> None:
            if self.album is None:
                self.status.text = "Selecione uma pasta primeiro."
                return
            self.status.text = "Indexando fotos..."
            self._background(
                self.album.refresh(),
                self._refresh_done,
                lambda error: self._show_error("Não foi possível indexar a pasta", error),
            )

        def _refresh_done(self, snapshot) -> None:
            self.photos = snapshot.photos
            self._last_document_snapshot = tuple(
                sorted((photo.document_id, photo.file_name) for photo in snapshot.photos)
            )
            self._draw_page()
            self.status.text = f"{len(self.photos)} foto(s) indexadas."

        def _apply_filter(self) -> None:
            if self.album is None:
                return
            try:
                date_from = date.fromisoformat(self.date_from.text) if self.date_from.text else None
                date_to = date.fromisoformat(self.date_to.text) if self.date_to.text else None
            except ValueError as error:
                self._show_error("Data inválida", error)
                return
            mode = self.completeness.text
            self.criteria = PhotoSearchCriteria(
                date_from=date_from,
                date_to=date_to,
                location=self.location.text or None,
                person=self.person.text or None,
                keyword=self.keyword.text or None,
                free_text=self.free_text.text or None,
                only_non_compliant=mode == "Não padrão",
                only_without_information=mode == "Sem informação",
                only_incomplete=mode == "Incompletos",
                only_complete=mode == "100% completos",
            )
            page = self.album.page(self.criteria, 0)
            self.filtered_photos = tuple(page.items)
            self.page_index = page.page_index
            self.carousel_index = 0
            self.status.text = f"Exibindo {len(page.items)} de {page.total_items} fotos."
            self._draw_photos(page.items)
            self.previous_button.disabled = not page.has_previous
            self.next_button.disabled = not page.has_next

        def _draw_page(self) -> None:
            if self.album is None:
                return
            page = self.album.page(self.criteria, page_index=self.page_index)
            self.filtered_photos = page.items
            self._draw_photos(page.items)
            self.previous_button.disabled = not page.has_previous
            self.next_button.disabled = not page.has_next

        def _draw_photos(self, photos: tuple[PhotoMetadata, ...]) -> None:
            self.gallery.clear_widgets()
            start = self.carousel_index * PAGE_TILE_COUNT
            visible = photos[start : start + PAGE_TILE_COUNT]
            for photo in visible:
                tile = BoxLayout(orientation="vertical")
                image = Image(allow_stretch=True, keep_ratio=True)
                image.bind(
                    on_touch_down=lambda widget, touch, item=photo: self._photo_touch(
                        widget, touch, item
                    )
                )
                tile.add_widget(image)
                tile.add_widget(
                    CheckBox(
                        size_hint_y=None,
                        height=34,
                        active=photo.document_id in self.marked,
                        on_active=lambda _checkbox, active, item=photo: self._toggle_mark(
                            item, active
                        ),
                    )
                )
                self.gallery.add_widget(tile)
                self._load_thumbnail(photo, image)
            self.previous_carousel_button.disabled = self.carousel_index == 0
            self.next_carousel_button.disabled = start + len(visible) >= len(photos)

        def _photo_touch(self, widget, touch, photo: PhotoMetadata) -> bool:
            if not widget.collide_point(*touch.pos):
                return False
            if touch.ud.get("photo_selection_handled"):
                return True
            touch.ud["photo_selection_handled"] = True
            self._select_photo(photo)
            if touch.is_double_tap:
                self._lightbox()
            return True

        def _load_thumbnail(self, photo: PhotoMetadata, image) -> None:
            if self.thumbnails is None:
                return

            def loaded(thumbnail) -> None:
                if thumbnail is None:
                    return
                try:
                    image.texture = CoreImage(
                        io.BytesIO(thumbnail.png_bytes),
                        ext="png",
                    ).texture
                except (OSError, ValueError) as error:
                    image.texture = None
                    self._show_error("Não foi possível exibir a miniatura", error)

            self._background(
                self.thumbnails.load(photo.document_id),
                loaded,
                lambda error: self._show_error("Não foi possível carregar a miniatura", error),
            )

        def _select_photo(self, photo: PhotoMetadata) -> None:
            self.selected = photo
            self.date_token.text = (
                photo.date_token
                if photo.date_token
                else photo.photo_date.strftime("%Y%m%d")
                if photo.photo_date
                else "AAAAMMDD"
            )
            self.edit_location.text = photo.location
            self.edit_people.text = ", ".join(photo.people)
            self.edit_keywords.text = ", ".join(photo.keywords)
            self.status.text = f"Selecionada: {photo.file_name}"

        def _toggle_mark(self, photo: PhotoMetadata, active: bool) -> None:
            if active:
                self.marked.add(photo.document_id)
            else:
                self.marked.discard(photo.document_id)

        def _draft(self) -> MetadataDraft:
            people = tuple(
                value.strip()
                for value in self.edit_people.text.split(",")
                if value.strip()
            )
            keywords = tuple(
                value.strip() for value in self.edit_keywords.text.split(",") if value.strip()
            )
            token = self.date_token.text.upper().strip()
            photo_date = None
            if len(token) == 8 and token.isdigit():
                try:
                    photo_date = date(int(token[:4]), int(token[4:6]), int(token[6:8]))
                except ValueError:
                    pass
            return MetadataDraft(token, photo_date, self.edit_location.text, people, keywords)

        def _selected_login(self) -> str:
            return self._profile_logins[self.user.text]

        def _profile_changed(self, display_name: str) -> None:
            avatar = self._profile_avatars.get(display_name)
            self.profile_avatar.source = avatar or ""
            self.profile_avatar.opacity = 1 if avatar else 0
            self.profile_avatar.reload()

        def _save(self, batch: bool = False) -> None:
            if self.editor is None:
                return
            if batch:
                selected = tuple(
                    photo for photo in self.photos if photo.document_id in self.marked
                )
            else:
                selected = (self.selected,) if self.selected is not None else ()
            if not selected:
                self.status.text = "Selecione pelo menos uma foto."
                return
            self._mutation_active = True
            self._background(
                self._plan_and_apply(tuple(item for item in selected if item is not None), batch),
                self._mutation_done,
                lambda error: self._mutation_error("Não foi possível salvar", error),
            )

        async def _plan_and_apply(self, selected: tuple[PhotoMetadata, ...], batch: bool):
            if self.editor is None:
                raise RuntimeError("Album is not open.")
            plan = await self.editor.plan(
                selected,
                self._draft(),
                self._selected_login(),
                date.today(),
                batch=batch,
            )
            return await self.editor.apply(plan)

        def _mutation_done(self, result) -> None:
            self._mutation_active = False
            self.marked.clear()
            self.status.text = (
                f"{result.succeeded} foto(s) alterada(s); {result.failed} falha(s)."
            )
            self.refresh()

        def _confirm_delete(self, selected_only: bool = False) -> None:
            if selected_only:
                selected = (self.selected,) if self.selected is not None else ()
            else:
                selected = tuple(
                    photo for photo in self.photos if photo.document_id in self.marked
                )
            if not selected or self.album is None:
                self.status.text = "Selecione ou marque pelo menos uma foto."
                return
            label = self.album.storage.capabilities.deletion_label
            content = BoxLayout(orientation="vertical")
            content.add_widget(Label(text=f"{label}: {len(selected)} foto(s)."))
            actions = BoxLayout(size_hint_y=None, height=48)
            popup = Popup(title="Confirmar exclusão", content=content, size_hint=(0.65, 0.4))
            actions.add_widget(Button(text="Cancelar", on_release=lambda _button: popup.dismiss()))

            def confirm(_button) -> None:
                popup.dismiss()
                if self.editor is not None:
                    self._mutation_active = True
                    self._background(
                        self.editor.delete(selected),
                        self._mutation_done,
                        lambda error: self._mutation_error(
                            "Não foi possível excluir", error
                        ),
                    )

            actions.add_widget(Button(text="Excluir", on_release=confirm))
            content.add_widget(actions)
            popup.open()

        def _lightbox(self) -> None:
            if self.selected is None or self.thumbnails is None:
                self.status.text = "Selecione uma foto para visualizar."
                return
            image = Image(allow_stretch=True, keep_ratio=True)
            image.color = (1, 1, 1, 1)
            content = BoxLayout(orientation="vertical", spacing=4)
            content.add_widget(image)
            controls = BoxLayout(size_hint_y=None, height=44, spacing=4)
            popup = Popup(
                title=self.selected.file_name,
                content=content,
                size_hint=(0.96, 0.96),
            )
            controls.add_widget(
                Button(
                    text="◀ Anterior",
                    on_release=lambda _button: self._navigate_lightbox(popup, image, -1),
                )
            )
            controls.add_widget(Button(text="Fechar", on_release=lambda _button: popup.dismiss()))
            controls.add_widget(
                Button(
                    text="Próxima ▶",
                    on_release=lambda _button: self._navigate_lightbox(popup, image, 1),
                )
            )
            content.add_widget(controls)
            popup.open()
            self._load_lightbox_image(self.selected, image, popup)

        def _load_lightbox_image(self, photo: PhotoMetadata, image, popup) -> None:
            if self.thumbnails is None:
                return
            request_id = getattr(image, "_preview_request_id", 0) + 1
            image._preview_request_id = request_id
            popup.title = photo.file_name
            self._background(
                self.thumbnails.load(photo.document_id, max_size=(2400, 1800)),
                lambda thumbnail: self._set_image_texture(
                    thumbnail, image, popup, request_id
                ),
                lambda error: self._show_error("Não foi possível abrir a foto", error),
            )

        def _set_image_texture(self, thumbnail, image, popup, request_id: int) -> None:
            if getattr(image, "_preview_request_id", 0) != request_id:
                return
            if thumbnail is None:
                self.status.text = f"Não foi possível decodificar: {popup.title}"
                return
            try:
                image.texture = CoreImage(
                    io.BytesIO(thumbnail.png_bytes),
                    ext="png",
                ).texture
            except (OSError, ValueError) as error:
                self._show_error("Não foi possível exibir a foto", error)

        def _navigate_lightbox(self, popup, image, offset: int) -> None:
            if not self.filtered_photos or self.selected is None:
                return
            try:
                current_index = self.filtered_photos.index(self.selected)
            except ValueError:
                current_index = 0
            new_index = min(max(current_index + offset, 0), len(self.filtered_photos) - 1)
            self._select_photo(self.filtered_photos[new_index])
            self._load_lightbox_image(self.selected, image, popup)

        def _change_page(self, offset: int) -> None:
            self.page_index = max(0, self.page_index + offset)
            self.carousel_index = 0
            self._draw_page()

        def _change_carousel(self, offset: int) -> None:
            if not self.filtered_photos:
                return
            carousel_count = (
                len(self.filtered_photos) + PAGE_TILE_COUNT - 1
            ) // PAGE_TILE_COUNT
            self.carousel_index = min(
                max(self.carousel_index + offset, 0),
                max(carousel_count - 1, 0),
            )
            self._draw_photos(self.filtered_photos)

        def _show_error(self, prefix: str, error: Exception) -> None:
            self.status.text = f"{prefix}: {error}"

        def _mutation_error(self, prefix: str, error: Exception) -> None:
            self._mutation_active = False
            self._show_error(prefix, error)

        def _poll_external_changes(self) -> None:
            if (
                self.album is None
                or self._polling
                or self._mutation_active
                or not self.album.storage.capabilities.watch
            ):
                return
            self._polling = True
            self._background(
                self.album.storage.list_documents(),
                self._poll_completed,
                self._poll_failed,
            )

        def _poll_completed(self, documents) -> None:
            self._polling = False
            snapshot = tuple(
                sorted((document.document_id, document.name) for document in documents)
            )
            if self._last_document_snapshot and snapshot != self._last_document_snapshot:
                self.refresh()

        def _poll_failed(self, _error: Exception) -> None:
            self._polling = False

        def _background(
            self,
            operation: Coroutine[Any, Any, Any],
            on_success: Callable[[Any], None],
            on_error: Callable[[Exception], None],
        ) -> None:
            future = asyncio.run_coroutine_threadsafe(operation, self._async_loop)

            def completed(done) -> None:
                try:
                    result = done.result()
                except Exception as error:
                    Clock.schedule_once(lambda _dt, caught=error: on_error(caught))
                    return
                Clock.schedule_once(lambda _dt: on_success(result))

            future.add_done_callback(completed)

        def stop(self) -> None:
            Clock.unschedule(self._poll_event)
            if self.thumbnails is not None:
                self.thumbnails.close()
            self._async_loop.call_soon_threadsafe(self._async_loop.stop)

    class PhotoAlbumOrganizerApp(App):
        def build(self):
            self.title = "Photo Album Organizer"
            return PhotoOrganizerRoot()

        def on_stop(self) -> None:
            self.root.stop()

    PhotoAlbumOrganizerApp().run()


if __name__ == "__main__":
    main()
