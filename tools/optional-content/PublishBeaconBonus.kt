import aurora.dreamiverse.sarga.contracts.core.*
import aurora.dreamiverse.sarga.execution.unreal.contracts.*
import aurora.dreamiverse.sarga.execution.unreal.core.*
import java.nio.file.Path

private fun <T> SargaResult<T>.result(): T = when (this) {
    is SargaResult.Success -> value
    is SargaResult.Failure -> error(diagnostic.message)
}

private fun artifact(path: Path) = ArtifactRef(path.fileName.toString(), ArtifactKind.TOOL_OUTPUT, path.toUri())

fun main(args: Array<String>) {
    val root = Path.of(args[0]).toRealPath()
    val context = RequestContext(ProjectScope(root, null), null, null, false)
    val action = UnrealDeliveryAction.OPTIONAL_CONTENT
    val format = "iostore"
    val channel = UnrealDeliveryChannel("beacon-local", "1", "1", root.resolve("published").toUri(),
        setOf(action), setOf(format), listOf("Beacon macOS base release and its cooked add-on"))
    val provider = UnrealDirectoryDeliveryProvider(channel)
    val directory = UnrealDeliveryAdapter(listOf(provider))
    val offered = directory.channels(context).result().single()
    check(offered.channel == channel)
    println("Eligible channel: ${offered.channel}")

    val packageReceipt = artifact(Path.of(args[1]).toRealPath())
    val buildId = args[2]
    val update = args.drop(3).map { Path.of(it).toRealPath() }
    check(update.map { it.fileName.toString().substringAfterLast('.') }.containsAll(listOf("pak", "utoc", "ucas")))
    val content = UnrealPackageContent(packageReceipt, update.map(::artifact), null, setOf(buildId))
    val selection = UnrealDeliverySelection(provider.identity, channel.id, channel.revision, action,
        "mac-arm64-development", format, content)
    val plan = directory.prepare(selection, context).result()
    val review = UnrealDeliveryReview(selection, plan.revision, channel.destination, plan.revision.value)
    val authorized = UnrealDeliveryAdapter(listOf(provider), UnrealDeliveryAuthorizer { observed, prepared, _ ->
        check(observed == review && prepared == plan && Path.of(prepared.channel.destination).startsWith(root))
        SargaResult.Success(Unit)
    })
    val receipt = authorized.submit(review, "beacon-$action-$buildId", context).result()
    val status = directory.status(receipt, context).result()
    check(status == receipt && status.status == UnrealDeliveryStatus.PUBLISHED)
    println("Base build: $buildId")
    println("$action: ${status.status} ${status.providerReceipt?.evidence}")
}
