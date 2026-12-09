<?php
/** Read-only verification for Prensa's Distinción MUNA Novedad. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) { return; }
$base = dirname( __DIR__ );
$manifest = json_decode( file_get_contents( $base . '/content/novedad-distincion-muna-20261209.json' ), true );
$fail = static function ( $condition, $message ) { if ( ! $condition ) { WP_CLI::error( $message ); } };
$ids = get_posts( array( 'post_type' => 'post', 'post_status' => 'publish', 'posts_per_page' => 2, 'meta_key' => '_ddna_news_source_id', 'meta_value' => $manifest['source_id'], 'fields' => 'ids' ) );
$fail( 1 === count( $ids ), 'Debe existir exactamente una Novedad con este source_id.' );
$id = $ids[0]; $post = get_post( $id );
$fail( $post->post_title === $manifest['title'], 'Título editorial distinto.' );
$fail( $post->post_name === $manifest['slug'], 'Slug distinto.' );
$fail( substr( $post->post_date, 0, 10 ) === $manifest['publication_date'], 'Fecha editorial distinta.' );
$fail( $post->post_content === wp_kses_post( $manifest['content'] ), 'Cuerpo editorial distinto.' );
$fail( has_term( 'novedad', 'post_tag', $id ) && has_category( 'novedades', $id ), 'Clasificación de Novedades faltante.' );
$fail( (bool) get_post_meta( $id, '_ddna_news_enabled', true ) && (bool) get_post_meta( $id, '_ddna_distincion_muna_import_complete', true ), 'Importación editorial incompleta.' );
$fail( ! get_post_meta( $id, '_ddna_news_carousel', true ), 'El material no indica carrusel.' );
$cover = get_post_thumbnail_id( $id );
$fail( $cover && get_post_meta( $cover, '_ddna_news_asset_sha256', true ) === $manifest['featured']['sha256'], 'Portada incorrecta.' );
$gallery = get_post_meta( $id, '_ddna_news_gallery', true );
$fail( is_array( $gallery ) && count( $gallery ) === count( $manifest['gallery'] ) && ! in_array( $cover, $gallery, true ), 'Galería incorrecta o portada repetida.' );
foreach ( $gallery as $index => $image_id ) {
	$fail( get_post_meta( $image_id, '_ddna_news_asset_sha256', true ) === $manifest['gallery'][ $index ]['sha256'], 'Imagen de galería fuera de orden: ' . ( $index + 1 ) );
	$fail( is_file( get_attached_file( $image_id ) ), 'Archivo de galería faltante: ' . ( $index + 1 ) );
}
$fail( is_file( get_attached_file( $cover ) ), 'Archivo de portada faltante.' );
$fail( get_post_meta( $id, '_ddna_news_date_policy', true ) === $manifest['date_policy'], 'Política de fecha distinta.' );
WP_CLI::success( 'ID ' . $id . ' | ' . get_permalink( $id ) . ' | título, fecha, cuerpo, términos, portada y 12 fotos: OK.' );
